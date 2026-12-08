
from phi.agent import Agent
from phi.model.google import Gemini
from pydantic import BaseModel, Field
from typing import Literal, Optional, List
from datetime import datetime
import os

from app.core.config import GEMINI_API_KEY, GEMINI_MODEL

os.environ["GOOGLE_API_KEY"] = GEMINI_API_KEY


# ============================================================
# 1. REPORT METADATA
# ============================================================

class ReportMetadata(BaseModel):
    report_id: str
    generated_at: datetime
    prepared_for: str = "SLEEK AI DEMO"
    application_id: Optional[str] = None
    request_date: datetime
    issue_date: datetime
    report_version: str = "DEMO-V1"
    report_type: Literal["DEMO_CREDIT_REPORT"] = "DEMO_CREDIT_REPORT"
    data_classification: Literal["DEMO_DATA"] = "DEMO_DATA"
    report_status: Literal["READY", "HUMAN_REVIEW"]


# ============================================================
# 2. CUSTOMER / INQUIRY INPUT INFORMATION
# ============================================================

class CustomerInformation(BaseModel):
    full_name: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    father_name: Optional[str] = None
    spouse_name: Optional[str] = None
    mother_name: Optional[str] = None

    date_of_birth: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None

    pan_number: Optional[str] = None
    mobile: Optional[str] = None
    email: Optional[str] = None

    current_address: Optional[str] = None
    other_address: Optional[str] = None

    category: Optional[str] = "INDIVIDUAL"


# ============================================================
# 3. CREDIT SCORE
# ============================================================

class CreditScoreFactor(BaseModel):
    factor: str
    description: str
    impact: Literal["POSITIVE", "NEGATIVE", "NEUTRAL"]


class CreditScoreSummary(BaseModel):
    score_name: str = "Sleek AI Simulated Score"
    score_range: str = "300-900"
    score: int = Field(ge=300, le=900)
    risk_category: Literal["LOW", "MEDIUM", "HIGH"]
    description: Optional[str] = None
    factors: List[CreditScoreFactor] = Field(
        default_factory=list,
        max_length=4
    )


# ============================================================
# 4. VERIFICATION SERVICES
# ============================================================

class VerificationResult(BaseModel):
    requested_service: str
    description: Optional[str] = None
    score: Optional[str] = None
    remarks: Optional[str] = None


# ============================================================
# 5. ACCOUNT SUMMARY
# ============================================================

class AccountSummary(BaseModel):
    total_accounts: int = 0

    active_accounts: int = 0
    overdue_accounts: int = 0
    closed_accounts: int = 0

    secured_accounts: int = 0
    unsecured_accounts: int = 0
    untagged_accounts: int = 0

    total_current_balance: float = 0
    current_balance_secured: float = 0
    current_balance_unsecured: float = 0

    total_sanctioned_amount: float = 0
    total_disbursed_amount: float = 0
    total_amount_overdue: float = 0


# ============================================================
# 6. GROUP ACCOUNT SUMMARY
# ============================================================

class GroupAccountCategorySummary(BaseModel):
    active: int = 0
    closed: int = 0
    default: int = 0

    disbursed_amount: float = 0
    installment_amount: float = 0
    current_balance: float = 0
    overdue_amount: float = 0

    max_worst_delinquency: int = 0


class GroupAccountSummary(BaseModel):
    total_accounts: int = 0
    total_mfis: int = 0

    own: GroupAccountCategorySummary = Field(
        default_factory=GroupAccountCategorySummary
    )

    other: GroupAccountCategorySummary = Field(
        default_factory=GroupAccountCategorySummary
    )


# ============================================================
# 7. ADDITIONAL SUMMARY
# ============================================================

class AdditionalSummary(BaseModel):
    number_of_grantors: int = 0
    number_of_active_grantors: int = 0
    number_of_delinquent_grantors: int = 0


# ============================================================
# 8. PERSONAL INFORMATION VARIATIONS
# ============================================================

class InformationVariation(BaseModel):
    recorded_value: str
    first_reported: Optional[str] = None
    last_reported: Optional[str] = None
    account_type: Optional[str] = None
    source_indicator: Optional[str] = None


class PersonalInformationVariations(BaseModel):
    name_variations: List[InformationVariation] = Field(
        default_factory=list
    )

    email_variations: List[InformationVariation] = Field(
        default_factory=list
    )

    dob_variations: List[InformationVariation] = Field(
        default_factory=list
    )

    phone_variations: List[InformationVariation] = Field(
        default_factory=list
    )

    id_variations: List[InformationVariation] = Field(
        default_factory=list
    )

    address_variations: List[InformationVariation] = Field(
        default_factory=list
    )


# ============================================================
# 9. EMPLOYMENT DETAILS
# ============================================================

class EmploymentInformation(BaseModel):
    occupation: Optional[str] = None
    employer_name: Optional[str] = None
    first_reported: Optional[str] = None
    last_reported: Optional[str] = None
    account_type: Optional[str] = None
    source_indicator: Optional[str] = None


# ============================================================
# 10. MONTHLY HISTORY STRUCTURES
# ============================================================

MONTHS = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"
]


class PaymentHistoryYear(BaseModel):
    year: int

    # Each list must contain 12 entries in Jan-Dec order.
    # Example: ["XXX/STD", "XXX/STD", "029/STD", ...]
    months: List[Optional[str]] = Field(
        default_factory=list,
        description="12 monthly payment status / asset classification values"
    )


class AmountHistoryYear(BaseModel):
    year: int

    # Values correspond to Jan-Dec.
    # Null means no information for that month.
    months: List[Optional[float]] = Field(
        default_factory=list,
        description="12 monthly INR values"
    )


# ============================================================
# 11. COLLATERAL / SECURITY DETAILS
# ============================================================

class CollateralSecurity(BaseModel):
    security_type: Optional[str] = None
    charge_type: Optional[str] = None
    security_value: Optional[float] = None
    valuation_date: Optional[str] = None


# ============================================================
# 12. LOAN ACCOUNT INFORMATION
# ============================================================

class LoanAccountDetails(BaseModel):
    account_number: Optional[str] = None
    account_type: Literal[
        "GOLD_LOAN",
        "KISAN_CREDIT_CARD",
        "BUSINESS_LOAN_PRIORITY_SECTOR_AGRICULTURE",
        "BUSINESS_LOAN",
        "HOME_LOAN",
        "PERSONAL_LOAN",
        "TWO_WHEELER_LOAN",
        "CAR_LOAN",
        "CREDIT_CARD",
        "OTHER"
    ]

    credit_grantor: Optional[str] = None
    lender_type: Optional[str] = None
    as_on_date: Optional[str] = None

    ownership: str = "INDIVIDUAL"

    account_status: Literal[
        "ACTIVE",
        "CLOSED",
        "OVERDUE",
        "SETTLED",
        "WRITTEN_OFF"
    ]

    disbursed_date: Optional[str] = None
    last_payment_date: Optional[str] = None
    closed_date: Optional[str] = None
    write_off_date: Optional[str] = None

    disbursed_amount: float = 0
    high_credit_amount: float = 0
    credit_limit: Optional[float] = None
    cash_limit: Optional[float] = None

    current_balance: float = 0
    last_paid_amount: Optional[float] = None

    installment_amount: Optional[float] = None
    installment_frequency: Optional[str] = None
    tenure_months: Optional[int] = None

    overdue_amount: float = 0

    account_in_dispute: bool = False
    account_remarks: Optional[str] = None

    income_frequency: Optional[str] = None
    interest_rate: Optional[float] = None
    occupation: Optional[str] = None

    principal_writeoff_amount: float = 0
    total_writeoff_amount: float = 0
    settlement_amount: float = 0

    asset_classification: Optional[str] = "STD"

    is_secured: bool = False
    collateral_details: List[CollateralSecurity] = Field(
        default_factory=list
    )

    payment_history: List[PaymentHistoryYear] = Field(
        default_factory=list
    )

    current_balance_history: List[AmountHistoryYear] = Field(
        default_factory=list
    )

    amount_paid_history: List[AmountHistoryYear] = Field(
        default_factory=list
    )

    high_credit_history: List[AmountHistoryYear] = Field(
        default_factory=list
    )


# ============================================================
# 13. CREDIT ENQUIRIES
# ============================================================

class CreditEnquiry(BaseModel):
    credit_grantor: Optional[str] = None
    enquiry_type: Optional[str] = None
    enquiry_date: str
    account_type: Optional[str] = None
    enquiry_amount: float = 0
    remarks: Optional[str] = None


# ============================================================
# 14. APPENDIX / CODE DEFINITIONS
# ============================================================

class AppendixEntry(BaseModel):
    section: str
    code: str
    description: str


# ============================================================
# 15. FINAL DEMO CREDIT REPORT
# ============================================================

class DemoCreditReportResult(BaseModel):

    generation_status: Literal["READY", "HUMAN_REVIEW"]

    report_metadata: ReportMetadata

    customer: CustomerInformation

    credit_score: Optional[CreditScoreSummary] = None

    verification: List[VerificationResult] = Field(
        default_factory=list
    )

    account_summary: AccountSummary = Field(
        default_factory=AccountSummary
    )

    group_account_summary: GroupAccountSummary = Field(
        default_factory=GroupAccountSummary
    )

    additional_summary: AdditionalSummary = Field(
        default_factory=AdditionalSummary
    )

    personal_information_variations: PersonalInformationVariations = Field(
        default_factory=PersonalInformationVariations
    )

    employment_details: List[EmploymentInformation] = Field(
        default_factory=list
    )

    account_information: List[LoanAccountDetails] = Field(
        default_factory=list
    )

    credit_enquiries: List[CreditEnquiry] = Field(
        default_factory=list
    )

    appendix: List[AppendixEntry] = Field(
        default_factory=list
    )

    disclaimer: str = (
        "DEMO REPORT - SIMULATED DATA ONLY. This report is "
        "generated by Sleek AI for demonstration and testing. "
        "It is not an official credit bureau report. It does not "
        "contain verified credit history and must not be used "
        "for lending, underwriting, eligibility, or credit "
        "approval decisions. All loan accounts, balances, "
        "payment histories, scores, enquiries and financial "
        "information are fictional."
    )


# ============================================================
# 16. AGENT
# ============================================================

crif_dummy_report_agent = Agent(
    name="sleek_ai_demo_credit_report_generator",

    role=(
        "Generate detailed, structured, simulated credit "
        "information reports for Sleek AI demonstrations."
    ),

    model=Gemini(id=GEMINI_MODEL),

    instructions=[
        """
        IDENTITY AND PURPOSE

        You are Sleek AI's simulated credit report generator.

        Generate a detailed DEMO CREDIT REPORT as structured JSON.
        The report must contain the sections and account-level
        information required by the supplied Pydantic schema.

        This report is inspired by the general structure of a
        multi-page credit information report. Do not copy any
        credit bureau's proprietary branding, logo, report ID,
        official identifiers, or exact proprietary score names.
        """,

        """
        STRICT DEMO DATA RULES

        - This is NOT an actual credit bureau report.
        - Never claim to access CRIF or any other credit bureau.
        - Never use CRIF branding or official identifiers.
        - Use only Sleek AI DEMO CREDIT REPORT terminology.
        - All generated financial information must be fictional.
        - All generated loan accounts must be clearly simulated.
        - Never present simulated data as verified customer history.
        - Never recommend actual loan approval or rejection.
        - Never claim PAN, Aadhaar, identity, or address verification.
        - Never generate a real bureau score.
        """,

        """
        CUSTOMER INFORMATION

        - Use only identity information supplied in the input.
        - Do not invent DOB, age, gender, father name, spouse name,
          mother name, phone, email, address, or occupation.
        - Use null when personal information is not supplied.
        - Mask PAN before returning it.
        - Never return a complete PAN.
        - Do not create variations of actual identity details
          unless the report explicitly classifies them as
          fictional DEMO variations.
        - Do not use the supplied PAN to perform any lookup.
        """,

        """
        REPORT METADATA

        - Generate a unique demo report ID prefixed with DEMO.
        - Use the current date and time for generated_at,
          request_date, and issue_date.
        - Use the supplied application ID if provided.
        - Set report_type to DEMO_CREDIT_REPORT.
        - Set data_classification to DEMO_DATA.
        - Set report_status consistently with generation_status.
        - Do not imitate real bureau reference numbers.
        """,

        """
        CREDIT SCORE

        - Generate a fictional score between 300 and 900.
        - Use the name Sleek AI Simulated Score.
        - Generate a LOW, MEDIUM, or HIGH simulated risk category.
        - Provide a short explanation.
        - Generate up to four score factors.
        - Factors must be based on the simulated loan data.
        - Do not imply that the score is a real credit bureau score.
        """,

        """
        VERIFICATION SECTION

        - Generate optional simulated verification service rows.
        - Every result must be marked as DEMO or SIMULATED.
        - Never claim that an external identity, PAN, or credit
          verification service was actually called.
        - Do not present simulated verification as a successful
          real-world verification.
        """,

        """
        ACCOUNT GENERATION

        Generate a realistic-looking but entirely fictional
        portfolio of approximately 5 to 10 loan accounts.

        Use suitable account types from the schema, such as:
        - GOLD_LOAN
        - KISAN_CREDIT_CARD
        - BUSINESS_LOAN_PRIORITY_SECTOR_AGRICULTURE
        - BUSINESS_LOAN
        - HOME_LOAN
        - PERSONAL_LOAN
        - TWO_WHEELER_LOAN
        - CAR_LOAN

        Vary account types, lenders, dates, statuses, amounts,
        repayment patterns, and collateral.

        Each account must contain:
        - Account type
        - Masked account number
        - Credit grantor
        - Lender type
        - As-on date
        - Ownership
        - Account status
        - Disbursed date
        - Last payment date
        - Closed date where applicable
        - Disbursed amount
        - High credit amount
        - Credit limit where applicable
        - Current balance
        - Last paid amount
        - Installment amount and frequency
        - Tenure
        - Overdue amount
        - Write-off information
        - Settlement amount
        - Interest rate where applicable
        - Occupation only when supplied or explicitly fictional
        - Asset classification
        - Secured/unsecured classification
        - Collateral details where applicable
        """,

        """
        MONTHLY ACCOUNT HISTORY

        For every generated account, generate historical data
        grouped by calendar year.

        Each year must contain 12 entries in this exact order:
        January, February, March, April, May, June, July,
        August, September, October, November, December.

        Generate all four history sections:

        1. Payment history / asset classification
        2. Current balance history
        3. Amount paid history
        4. High credit history

        Use null for months before account opening, after account
        closure, or where no data is reported.

        Payment history should use fictional codes such as:
        XXX/STD, 000/STD, 029/STD, 059/STD, 089/STD,
        000/SMA, 030/SUB, 060/DBT, 090/LOS.

        These are illustrative demo codes only.
        Do not imply they were reported by an actual institution.

        Make monthly balances and payments plausible.
        Do not show payments before account opening.
        Do not show activity after account closure.
        Closed accounts should normally have zero current balance.
        Active accounts should have a non-negative current balance.
        Do not create negative monetary values.

        The final monthly balance must agree with the account's
        current balance when the account is active or overdue.
        For closed accounts, the final balance should be zero.
        """,

        """
        COLLATERAL / SECURITY

        - Generate collateral only for secured accounts.
        - Examples include Gold, Property, Vehicle, and Equipment.
        - Generate fictional security values and valuation dates.
        - Do not create collateral for unsecured loans.
        - Keep collateral information consistent with account type.
        """,

        """
        ACCOUNT SUMMARY

        Populate all account summary values using the generated
        account_information records.

        Ensure:
        - total_accounts equals the number of generated accounts.
        - active_accounts equals the ACTIVE account count.
        - closed_accounts equals the CLOSED account count.
        - overdue_accounts equals the OVERDUE account count.
        - secured_accounts equals secured account count.
        - unsecured_accounts equals unsecured account count.
        - total_current_balance equals the sum of current balances.
        - total_sanctioned_amount equals the sum of sanctioned/
          disbursed amounts.
        - total_disbursed_amount equals the sum of disbursed amounts.
        - total_amount_overdue equals the sum of overdue amounts.
        - Secured and unsecured current balances reconcile with
          total current balance.

        Do not include closed account balances in active exposure
        if their final balance is zero.
        """,

        """
        GROUP ACCOUNT SUMMARY

        Generate a simulated group-level summary.

        - Separate own and other account categories.
        - Include active, closed, and default counts.
        - Include disbursed, installment, current balance,
          overdue, and maximum delinquency amounts.
        - Use zero values when no group accounts are generated.
        - Do not confuse group account totals with individual
          account summary totals.
        """,

        """
        ADDITIONAL SUMMARY

        - Generate the number of fictional credit grantors.
        - Generate the number of active grantors.
        - Generate the number of delinquent grantors.
        - These values must be consistent with generated accounts.
        """,

        """
        PERSONAL INFORMATION VARIATIONS

        Populate the following separate categories:
        - Name variations
        - Email variations
        - DOB variations
        - Phone variations
        - ID variations
        - Address variations

        These must be explicitly fictional DEMO variations.
        Do not invent or imply that the variations were reported
        by real financial institutions.

        Use fictional source indicators such as DEMO_BANK_01.
        Mask all identity numbers.
        Use only the supplied customer value as the primary
        identity value.
        If a variation is not needed, return an empty list.
        """,

        """
        EMPLOYMENT DETAILS

        - Do not invent actual employment details.
        - If employment information is not supplied, any generated
          employment entry must be explicitly fictional.
        - Use DEMO source indicators.
        - Include first reported and last reported dates only
          for simulated records.
        """,

        """
        CREDIT ENQUIRIES

        Generate approximately 2 to 6 fictional credit enquiries
        within the previous 24 months.

        Include:
        - Credit grantor
        - Enquiry type
        - Enquiry date
        - Account type
        - Enquiry amount
        - Remarks

        Use fictional lender names or DEMO lender identifiers.
        Never imply that a real institution made these enquiries.
        Do not create enquiry dates in the future.
        """,

        """
        APPENDIX

        Populate the appendix with explanations for the
        illustrative payment and asset classification codes.

        Include definitions for:
        - STD
        - SMA
        - SUB
        - DBT
        - LOS
        - XXX
        - -

        Clearly state that these are illustrative demo
        explanations and not an official bureau codebook.
        """,

        """
        FINAL VALIDATION

        Before returning the report, check:

        1. Every required Pydantic field is populated.
        2. Every account has all four monthly history sections.
        3. Every monthly history year contains exactly 12 entries.
        4. No negative monetary values exist.
        5. Account summary values match account records.
        6. Secured and unsecured totals reconcile.
        7. Closed account balances are zero.
        8. Active account balances are consistent.
        9. Credit enquiries fall within the previous 24 months.
        10. Personal information not supplied by the input is null.
        11. All generated financial records are fictional.
        12. DEMO classification and disclaimer are present.

        If required identity input is missing or invalid,
        set generation_status to HUMAN_REVIEW.

        If identity input is sufficient, set generation_status
        to READY. This only means the demo report can be generated;
        it does not mean the identity has been verified.

        Return structured Pydantic output only.
        Do not generate HTML, Markdown, code, or file paths.
        """
    ],

    response_model=DemoCreditReportResult,

    markdown=False,

    show_tool_calls=False,
)
