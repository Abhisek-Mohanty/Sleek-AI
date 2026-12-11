import base64
import io
import secrets
from typing import Any
import boto3
from botocore.client import Config as BotoConfig
from sqlalchemy import or_
from starlette.exceptions import HTTPException
from sqlalchemy.orm import load_only, contains_eager, joinedload
import re

from app.api.response.http_response import SendErrorResponse, SendExportResponse, SendSuccessResponse
from app.core.config import (
    MSG91,
    SUPABASE_S3_ACCESS_KEY_ID,
    SUPABASE_S3_SECRET_ACCESS_KEY,
    SUPABASE_S3_BUCKET_NAME,
    SUPABASE_S3_BUCKET_REGION,
    SUPABASE_S3_BUCKET_URL,
)

from app.resources.constant import COMMUNICATION_TYPE, ENQUIRY_STATUS, STATUS
from app.resources.helper.common import *
from app.db.repositories.base import BaseRepository
from app.resources.helper.moment import Moment
from fastapi.encoders import jsonable_encoder
from app.agents.manager import ManagerRepositories
from app.agents.crifReport import crifReport

from app.models.domain.db import *
import requests



class EnquiryRepository(BaseRepository):  
    async def getList(self, paggination=None, filter=None):
        try:
            query = self.db_session.query(
                Enquiry
            )

            if filter:
                if filter.get("email"):
                    query = query.filter(Enquiry.email == filter["email"])
                if filter.get("mobile"):
                    query = query.filter(Enquiry.mobile == filter["mobile"])
                if filter.get("status") is not None and filter.get("status") != "":
                    query = query.filter(Enquiry.status == filter["status"])
                if filter.get("type") is not None and filter.get("type") != "":
                    query = query.filter(Enquiry.sourceType == filter["type"])
                if filter.get("name"):
                    name_term = f"%{filter['name']}%"
                    query = query.filter(
                        or_(
                            Enquiry.firstName.ilike(name_term),
                            Enquiry.lastName.ilike(name_term)
                        )
                    )
                if filter.get("search"):
                    search_term = f"%{filter['search']}%"
                    query = query.filter(
                        or_(
                            Enquiry.firstName.ilike(search_term),
                            Enquiry.lastName.ilike(search_term),
                            Enquiry.email.ilike(search_term),
                            Enquiry.mobile.ilike(search_term)
                        )
                    )

            if paggination and paggination.get("limit") is not None:
                limit = int(paggination["limit"])
                offset = int(paggination.get("offset") or 0)
                if offset > 1:
                    offset = (offset - 1) * limit
                elif offset == 1:
                    offset = 0
                query = query.offset(offset).limit(limit)

            enquiries = query.all()

            print("\n\n\n\n\n",enquiries)

            return SendSuccessResponse(
                message="Enquiries fetched successfully.",
                data=enquiries
            )
        
        except Exception as error:
            raise error

    async def enquiryCreate(self,payload):
        try:
            oEnquiry = self.db_session.query(
                    Enquiry
                ).filter( 
                    Enquiry.mobile == getAttr(payload,"mobile",None) 
                ).first()
                
            if (oEnquiry):
                 return SendErrorResponse(
                            message = "Enquiry with same mobile number already exist."
                        ).send()
                     
            mobile_number = payload.get("mobile", None)
            
            if mobile_number and len(str(mobile_number)) < 10:
                return SendErrorResponse(
                    message = "Mobile number must be at least 10 digits long."
                ).send() 
            
            oEnquiry = self.mapDataToModel(Enquiry( ),payload)
            oEnquiry = self.save(oEnquiry)
            oEnquiry.createdAt = Moment().now
            oEnquiry.updatedAt = Moment().now
            
            oEnquiry.enquiryNumber = "EQ-" + str(oEnquiry.id).rjust(9, '0')
                
            oResEnquiry = jsonable_encoder(oEnquiry)
            
            self.db_session.commit()
            return SendSuccessResponse(
                message = "Enquiry detail saved.",
                data = oResEnquiry
            ).send()
        except HTTPException as error:
            raise error

    async def pushAgent(self, payload):
        try:
            enquiriesId = getAttr(payload, "id", None)
            oEnquiry = self.db_session.query(Enquiry).filter(Enquiry.id == enquiriesId).first()
            if not oEnquiry:
                return SendErrorResponse(
                        message = "Enquiry not found."
                    ).send()
            print("\n\n\n\n\n\n\n\n",jsonable_encoder(oEnquiry))

            result = await ManagerRepositories.mangerWork(self,jsonable_encoder(oEnquiry))

            
            return SendSuccessResponse(
                message = f"{enquiriesId} enquiry(s) pushed to pipeline successfully.",
                data = {"enquiries": enquiriesId}
            ).send()
        except HTTPException as error:
            raise error


    def _upload_html_to_supabase_s3(self, html_content: str, object_key: str) -> dict:
        if not all([
            SUPABASE_S3_ACCESS_KEY_ID,
            SUPABASE_S3_SECRET_ACCESS_KEY,
            SUPABASE_S3_BUCKET_NAME,
            SUPABASE_S3_BUCKET_URL,
        ]):
            raise ValueError("Supabase S3 configuration is incomplete.")

        html_bytes = html_content.encode("utf-8")

        s3_client = boto3.client(
            "s3",
            endpoint_url=SUPABASE_S3_BUCKET_URL,
            region_name=SUPABASE_S3_BUCKET_REGION or None,
            aws_access_key_id=SUPABASE_S3_ACCESS_KEY_ID,
            aws_secret_access_key=SUPABASE_S3_SECRET_ACCESS_KEY,
            config=BotoConfig(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
            ),
        )

        s3_client.put_object(
            Bucket=SUPABASE_S3_BUCKET_NAME,
            Key=object_key,
            Body=html_bytes,
            ContentType="text/html; charset=utf-8",
        )

        presigned_url = s3_client.generate_presigned_url(
            "get_object",
            Params={"Bucket": SUPABASE_S3_BUCKET_NAME, "Key": object_key},
            ExpiresIn=3600,
        )

        return {
            "bucket": SUPABASE_S3_BUCKET_NAME,
            "region": SUPABASE_S3_BUCKET_REGION,
            "key": object_key,
            "fileUrl": f"{SUPABASE_S3_BUCKET_URL.rstrip('/')}/{SUPABASE_S3_BUCKET_NAME}/{object_key}",
            "presignedUrl": presigned_url,
            "fileSizeBytes": len(html_bytes),
        }

    def _send_final_report_email(self,oEnquiry,pan: str,report_dict: dict,html_content: str,file_name: str,) -> dict:
        try:
            recipient_name = f"{oEnquiry.firstName or ''} {oEnquiry.lastName or ''}".strip() or "Customer"
            recipient_email = "abhisek.course@gmail.com"

            score_info = report_dict.get("credit_score", {}) or {}
            crif_score = score_info.get("score")
            acct_summary = report_dict.get("account_summary", {}) or {}
            accounts = report_dict.get("account_information", []) or []

            active_loan_count = acct_summary.get("active_accounts")
            if active_loan_count is None:
                active_loan_count = sum(1 for acc in accounts if acc.get("account_status") == "ACTIVE")

            total_active_emi = sum(
                (acc.get("installment_amount") or 0)
                for acc in accounts
                if acc.get("account_status") == "ACTIVE" and acc.get("installment_amount")
            )
            estimate_emi_saving = (
                format_currency(round(total_active_emi * 0.15)) if total_active_emi > 0 else "₹0"
            )

            html_b64 = base64.b64encode(html_content.encode("utf-8")).decode("ascii")

            url = "https://control.msg91.com/api/v5/email/send"
            headers = {
                "accept": "application/json",
                "authkey": MSG91,
                "content-type": "application/json",
            }

            email_payload = {
                "recipients": [
                    {
                        "to": [
                            {
                                "name": recipient_name,
                                "email": recipient_email,
                            }
                        ],
                        "variables": {
                            "customerName": recipient_name,
                            "panLastFourdigit": pan[-4:],
                            "fileName": file_name,
                            "crifscore": str(crif_score) if crif_score is not None else "",
                            "estimateEMISaving": estimate_emi_saving,
                            "activeLoanCount": str(active_loan_count),
                        },
                    }
                ],
                "from": {
                    "name": "Sleek AI",
                    "email": "info@08w1b4.mailer91.com",
                },
                "domain": "08w1b4.mailer91.com",
                "attachments": [
                    {
                        "file": f"data:text/html;base64,{html_b64}",
                        "fileName": file_name,
                    }
                ],
                "template_id": "final_Report",
            }

            response = requests.post(url, json=email_payload, headers=headers, timeout=15)
            try:
                mail_result = response.json()
            except ValueError:
                mail_result = {"status": "error", "raw": response.text}

            is_success = response.ok and mail_result.get("status") == "success"

            log_payload = {
                "to": recipient_email,
                "template_id": "final_Report",
                "variables": email_payload["recipients"][0]["variables"],
                "fileName": file_name,
                "response": mail_result,
            }
            now = Moment().now
            oCommunication = CommunicationLog(
                enquiryId=oEnquiry.id,
                communicationType=COMMUNICATION_TYPE.WELCOME_INITIAL.value,
                message=json.dumps(log_payload),
                status=STATUS.SUCCESS.value if is_success else STATUS.FAILED.value,
                updatedAt=now,
                createdAt=now,
            )
            self.save(oCommunication)

            if is_success:
                oEnquiry.status = ENQUIRY_STATUS.CRIF_RECEIVED.value
                oEnquiry.updatedAt = now

            self.db_session.commit()

            return {
                "emailSent": is_success,
                "recipientEmail": recipient_email,
                "variables": email_payload["recipients"][0]["variables"],
                "mailResponse": mail_result,
            }
        except Exception as error:
            raise error

    async def collectPan(self, payload, id ):
        try:
            oEnquiry = self.db_session.query(Enquiry).filter(Enquiry.id == id).first()
            self.notFound(oEnquiry)
            pan = getAttr(payload,"pan")
            if isinstance(pan, str):
                pan = pan.strip().upper()
            if not pan or not bool(re.fullmatch(r"^[A-Z]{3}[PCHABFLJGT][A-Z][0-9]{4}[A-Z]$", pan)):
                return SendErrorResponse(
                        message = "Please provide valid PAN."
                    ).send()
            full_name = f"{oEnquiry.firstName or ''} {oEnquiry.lastName or ''}".strip() or "Customer"
            customer_Data = {
                            "panNumber": pan,
                            "firstName": oEnquiry.firstName,
                            "lastName": oEnquiry.lastName,
                            "fullName": full_name,
                            "fatherName": "Sample Father",
                            "category": "INDIVIDUAL"
                        }
            oReport = crifReport.crif_dummy_report_agent.run(json.dumps(customer_Data))
            result = oReport.content
            report_dict = to_dict(result)
            htmlContent = self.render_html_report(report_dict)

            timestamp = Moment().now.strftime("%Y%m%d%H%M%S")
            file_name = f"{oEnquiry.enquiryNumber or oEnquiry.id}_{pan}_{timestamp}.html"
            object_key = f"crif-reports/{file_name}"
            upload_info = self._upload_html_to_supabase_s3(htmlContent, object_key)

            email_info = self._send_final_report_email(
                oEnquiry=oEnquiry,
                pan=pan,
                report_dict=report_dict,
                html_content=htmlContent,
                file_name=file_name,
            )

            if not email_info["emailSent"]:
                return SendErrorResponse(
                    message="Credit report uploaded to Supabase S3, but failed to send email to customer.",
                    data={
                        "enquiryId": oEnquiry.id,
                        "panNumber": pan,
                        **upload_info,
                        **email_info,
                    },
                ).send()

            return SendSuccessResponse(
                message="Credit report HTML generated, uploaded to Supabase S3, and emailed to customer.",
                data={
                    "enquiryId": oEnquiry.id,
                    "panNumber": pan,
                    **upload_info,
                    **email_info,
                },
            ).send()
        except HTTPException as error:
            raise error
        except Exception as error:
            return SendErrorResponse(
                message=f"Failed to generate or upload CRIF HTML report: {str(error)}"
            ).send()


    def render_html_report(self,data) -> str:
        app_meta = data.get("report_meta", {})
        customer = data.get("customer", {})
        score_info = data.get("credit_score", {})
        acct_summary = data.get("account_summary", {})
        accounts = data.get("account_information", [])
        enquiries = data.get("credit_enquiries", [])
        disclaimer = data.get("disclaimer", "")

        verifications = {
            item.get("requested_service"): item.get("score")
            for item in data.get("verification", [])
        }
        identity_badge = verifications.get("SIMULATED_IDENTITY_CHECK", "N/A")
        pan_badge = verifications.get("SIMULATED_PAN_VALIDATION", "N/A")

        emp_list = data.get("employment_details", [])
        emp_str = "N/A"
        if emp_list:
            emp = emp_list[0]
            emp_str = f"{emp.get('occupation', 'N/A')} ({emp.get('employer_name', 'N/A')})"

        factors_html = "".join([
            f"""
            <div class="factor-item">
            <span>{f.get('factor', '')}</span>
            <span class="badge badge-{'success' if f.get('impact') == 'POSITIVE' else 'info'}">
                {f.get('impact', '').capitalize()}
            </span>
            </div>
            """
            for f in score_info.get("factors", [])
        ])

        account_rows = "".join([
            f"""
            <tr>
            <td>
                <strong>{acc.get('account_number')}</strong><br>
                <small style="color: var(--text-muted)">Opened: {acc.get('disbursed_date', 'N/A')}</small>
            </td>
            <td>{acc.get('credit_grantor', 'N/A')}</td>
            <td>{acc.get('account_type', '').replace('_', ' ')} {'(Secured)' if acc.get('is_secured') else ''}</td>
            <td>{format_currency(acc.get('disbursed_amount') or acc.get('high_credit_amount'))}</td>
            <td>{format_currency(acc.get('current_balance'))}</td>
            <td>{format_currency(acc.get('installment_amount')) + (' /mo' if acc.get('installment_frequency') == 'MONTHLY' else '') if acc.get('installment_amount') else 'Revolving' if acc.get('installment_frequency') == 'REVOLVING' else '-'}</td>
            <td>
                <span class="badge badge-{'active' if acc.get('account_status') == 'ACTIVE' else 'closed'}">
                {acc.get('account_status')}
                </span>
            </td>
            </tr>
            """
            for acc in accounts
        ])

        months_abbr = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
        payment_cells = ""
        for acc in accounts:
            history_list = acc.get("payment_history", [])
            if history_list:
                history_2024 = next((h for h in history_list if h.get("year") == 2024), None)
                if history_2024:
                    payment_cells = "".join([
                        f"""
                        <div class="history-cell">
                        <span class="cell-label">{month}</span>
                        <span class="cell-val {'none' if not val else ''}">{val or '-'}</span>
                        </div>
                        """
                        for month, val in zip(months_abbr, history_2024.get("months", []))
                    ])
                    break

        enquiry_rows = "".join([
            f"""
            <tr>
            <td>{enq.get('credit_grantor')}</td>
            <td>{enq.get('account_type', '').replace('_', ' ')}</td>
            <td>{enq.get('enquiry_date')}</td>
            <td class="text-right">{format_currency(enq.get('enquiry_amount'))}</td>
            </tr>
            """
            for enq in enquiries
        ])

        return f"""<!DOCTYPE html>
                    <html lang="en">
                    <head>
                    <meta charset="UTF-8">
                    <meta name="viewport" content="width=device-width, initial-scale=1.0">
                    <title>Credit Report - {customer.get('full_name', '').title()}</title>
                    <style>
                        :root {{
                        --primary: #1e3a8a;
                        --primary-light: #eff6ff;
                        --primary-dark: #172554;
                        --success: #15803d;
                        --success-bg: #dcfce7;
                        --text-main: #0f172a;
                        --text-muted: #64748b;
                        --border: #e2e8f0;
                        --bg-page: #f8fafc;
                        --bg-card: #ffffff;
                        --font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
                        }}
                        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
                        body {{
                        font-family: var(--font-family);
                        background-color: var(--bg-page);
                        color: var(--text-main);
                        line-height: 1.5;
                        padding: 24px;
                        }}
                        .container {{
                        max-width: 1100px;
                        margin: 0 auto;
                        display: flex;
                        flex-direction: column;
                        gap: 20px;
                        }}
                        .card {{
                        background: var(--bg-card);
                        border: 1px solid var(--border);
                        border-radius: 8px;
                        padding: 20px;
                        }}
                        .header-bar {{
                        display: flex;
                        justify-content: space-between;
                        border-bottom: 2px solid var(--primary);
                        padding-bottom: 16px;
                        }}
                        .brand-title {{
                        font-size: 24px;
                        font-weight: 700;
                        color: var(--primary);
                        text-transform: uppercase;
                        }}
                        .badge {{
                        display: inline-block;
                        padding: 2px 8px;
                        font-size: 11px;
                        font-weight: 700;
                        border-radius: 4px;
                        text-transform: uppercase;
                        }}
                        .badge-success {{ background-color: var(--success-bg); color: var(--success); }}
                        .badge-info {{ background-color: var(--primary-light); color: var(--primary); }}
                        .badge-active {{ background-color: #e0f2fe; color: #0369a1; }}
                        .badge-closed {{ background-color: #f1f5f9; color: #475569; }}
                        .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }}
                        .grid-4 {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }}
                        .section-title {{
                        font-size: 16px;
                        font-weight: 700;
                        color: var(--primary-dark);
                        margin-bottom: 12px;
                        border-bottom: 1px solid var(--border);
                        padding-bottom: 6px;
                        }}
                        .dl-list {{
                        display: grid;
                        grid-template-columns: 130px 1fr;
                        row-gap: 8px;
                        font-size: 13px;
                        }}
                        .dl-label {{ color: var(--text-muted); font-weight: 500; }}
                        .dl-value {{ font-weight: 600; }}
                        .score-container {{ display: flex; align-items: center; gap: 20px; margin-bottom: 16px; }}
                        .score-circle {{
                        width: 90px;
                        height: 90px;
                        border-radius: 50%;
                        border: 4px solid var(--success);
                        display: flex;
                        flex-direction: column;
                        align-items: center;
                        justify-content: center;
                        background: var(--success-bg);
                        flex-shrink: 0;
                        }}
                        .score-num {{ font-size: 26px; font-weight: 800; color: var(--success); }}
                        .score-scale {{ font-size: 10px; color: var(--text-muted); }}
                        .factor-item {{
                        display: flex;
                        justify-content: space-between;
                        align-items: center;
                        padding: 6px 0;
                        border-bottom: 1px dashed var(--border);
                        font-size: 12px;
                        }}
                        .kpi-card {{
                        background: #f1f5f9;
                        border-radius: 6px;
                        padding: 12px;
                        text-align: center;
                        }}
                        .kpi-val {{ font-size: 18px; font-weight: 700; color: var(--primary-dark); }}
                        .kpi-lbl {{ font-size: 11px; color: var(--text-muted); text-transform: uppercase; font-weight: 600; }}
                        table {{ width: 100%; border-collapse: collapse; font-size: 12px; margin-top: 8px; }}
                        th, td {{ border: 1px solid var(--border); padding: 8px 10px; text-align: left; }}
                        th {{ background-color: #f8fafc; font-weight: 600; color: var(--text-muted); }}
                        .text-right {{ text-align: right; }}
                        .history-grid {{ display: grid; grid-template-columns: repeat(12, 1fr); gap: 4px; margin-top: 8px; }}
                        .history-cell {{
                        background: #f8fafc;
                        border: 1px solid var(--border);
                        border-radius: 3px;
                        padding: 4px 2px;
                        text-align: center;
                        font-size: 9px;
                        }}
                        .cell-label {{ font-weight: 700; color: var(--text-muted); display: block; }}
                        .cell-val {{ font-weight: 600; color: var(--success); }}
                        .cell-val.none {{ color: #94a3b8; }}
                        .disclaimer-box {{
                        font-size: 11px;
                        color: var(--text-muted);
                        background-color: #fffbeb;
                        border: 1px solid #fef3c7;
                        padding: 12px;
                        border-radius: 6px;
                        }}
                    </style>
                    </head>
                    <body>
                    <div class="container">
                        <div class="card header-bar">
                        <div>
                            <div class="brand-title">Credit Assessment Report</div>
                            <p style="font-size: 13px; color: var(--text-muted); margin-top: 4px;">
                            Prepared for: <strong>{app_meta.get('prepared_for', 'N/A')}</strong>
                            </p>
                        </div>
                        <div style="text-align: right; font-size: 13px; color: var(--text-muted);">
                            <div><strong>Application ID:</strong> {app_meta.get('application_id', 'N/A')}</div>
                            <div><strong>Issue Date:</strong> {app_meta.get('issue_date', 'N/A')}</div>
                            <div style="margin-top: 4px;">
                            <span class="badge badge-info">{app_meta.get('report_version', 'V1')}</span>
                            <span class="badge badge-success">{app_meta.get('report_status', 'READY')}</span>
                            </div>
                        </div>
                        </div>

                        <div class="grid-2">
                        <div class="card">
                            <div class="section-title">Borrower Profile</div>
                            <div class="dl-list">
                            <span class="dl-label">Full Name</span>
                            <span class="dl-value" style="text-transform: capitalize;">{customer.get('full_name', 'N/A')}</span>
                            <span class="dl-label">PAN Number</span>
                            <span class="dl-value">{customer.get('pan_number', 'N/A')}</span>
                            <span class="dl-label">Father's Name</span>
                            <span class="dl-value">{customer.get('father_name', 'N/A')}</span>
                            <span class="dl-label">Category</span>
                            <span class="dl-value">{customer.get('category', 'INDIVIDUAL')}</span>
                            <span class="dl-label">Employment</span>
                            <span class="dl-value">{emp_str}</span>
                            <span class="dl-label">Identity Check</span>
                            <span class="dl-value"><span class="badge badge-success">{identity_badge}</span></span>
                            <span class="dl-label">PAN Validation</span>
                            <span class="dl-value"><span class="badge badge-success">{pan_badge}</span></span>
                            </div>
                        </div>

                        <div class="card">
                            <div class="section-title">Score Analysis</div>
                            <div class="score-container">
                            <div class="score-circle">
                                <div class="score-num">{score_info.get('score', '-')}</div>
                                <div class="score-scale">{score_info.get('score_range', '300-900')}</div>
                            </div>
                            <div>
                                <h4 style="font-size: 15px; font-weight: 700; margin-bottom: 4px;">
                                {score_info.get('score_name', 'Credit Score')} 
                                <span class="badge badge-success">{score_info.get('risk_category', 'LOW')} RISK</span>
                                </h4>
                                <p style="font-size: 12px; color: var(--text-muted);">{score_info.get('description', '')}</p>
                            </div>
                            </div>
                            <div>{factors_html}</div>
                        </div>
                        </div>

                        <div class="card">
                        <div class="section-title">Account Portfolio Overview</div>
                        <div class="grid-4" style="margin-bottom: 12px;">
                            <div class="kpi-card">
                            <div class="kpi-val">{acct_summary.get('total_accounts', 0)}</div>
                            <div class="kpi-lbl">Total Accounts</div>
                            </div>
                            <div class="kpi-card">
                            <div class="kpi-val">{acct_summary.get('active_accounts', 0)}</div>
                            <div class="kpi-lbl">Active Accounts</div>
                            </div>
                            <div class="kpi-card">
                            <div class="kpi-val">{format_currency(acct_summary.get('total_current_balance', 0))}</div>
                            <div class="kpi-lbl">Current Balance</div>
                            </div>
                            <div class="kpi-card">
                            <div class="kpi-val" style="color: var(--success);">{format_currency(acct_summary.get('total_amount_overdue', 0))}</div>
                            <div class="kpi-lbl">Total Overdue</div>
                            </div>
                        </div>
                        <div class="grid-4">
                            <div class="kpi-card">
                            <div class="kpi-val">{format_currency(acct_summary.get('total_disbursed_amount', 0))}</div>
                            <div class="kpi-lbl">Total Disbursed</div>
                            </div>
                            <div class="kpi-card">
                            <div class="kpi-val">{format_currency(acct_summary.get('current_balance_secured', 0))}</div>
                            <div class="kpi-lbl">Secured Balance</div>
                            </div>
                            <div class="kpi-card">
                            <div class="kpi-val">{format_currency(acct_summary.get('current_balance_unsecured', 0))}</div>
                            <div class="kpi-lbl">Unsecured Balance</div>
                            </div>
                            <div class="kpi-card">
                            <div class="kpi-val">{data.get('additional_summary', {}).get('number_of_grantors', 0)}</div>
                            <div class="kpi-lbl">Total Grantors</div>
                            </div>
                        </div>
                        </div>

                        <div class="card">
                        <div class="section-title">Credit Facilities Detail</div>
                        <table>
                            <thead>
                            <tr>
                                <th>Account Details</th>
                                <th>Lender</th>
                                <th>Type</th>
                                <th>Sanctioned</th>
                                <th>Balance</th>
                                <th>EMI</th>
                                <th>Status</th>
                            </tr>
                            </thead>
                            <tbody>{account_rows}</tbody>
                        </table>

                        {f'''
                        <div style="margin-top: 18px;">
                            <h5 style="font-size: 13px; font-weight: 600; margin-bottom: 6px;">2024 Payment Track Record</h5>
                            <div class="history-grid">{payment_cells}</div>
                        </div>
                        ''' if payment_cells else ''}
                        </div>

                        <div class="card">
                        <div class="section-title">Credit Enquiries (Past Records)</div>
                        <table>
                            <thead>
                            <tr>
                                <th>Grantor</th>
                                <th>Facility</th>
                                <th>Enquiry Date</th>
                                <th class="text-right">Requested Amount</th>
                            </tr>
                            </thead>
                            <tbody>{enquiry_rows}</tbody>
                        </table>
                        </div>

                        <div class="disclaimer-box">
                        <strong>Notice:</strong> {disclaimer}
                        </div>
                    </div>
                    </body>
                    </html>
                    """