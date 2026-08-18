"""
Read-only ORM models for the in-house CRM database.

These models map to EXISTING tables in the CRM PostgreSQL database.
The recommendation engine ONLY reads from these tables — it never writes.
The CRM team owns the schema; we adapt to it.

CRM Rights Contract Schema:
    Contract No, Contract Name, Contract Status, WBS Code, Reference Key,
    Title Name, From episode, To episode, Title Type, Genre, Release Date,
    Master Language, Agreement Date, Rights, Countries, SubTitles, Dubbing,
    Rights From, Rights To, Exclusivity, Sublicencing, Restriction,
    Is Multiple Runs, Total Run, Currency Name, Total Amount, IPR

CRM Deal History Schema:
    Deal No, Deal Date, Territory Name, Client, Mode Of Payments,
    Channel Name, Created By, Created Date, Remarks, Title,
    Language Name, From Eps, To Eps, Rate Per Episode, Additional Charges,
    Total Duration, Currency, Total Amount, No of Telecast, Exclusivity,
    Rights From, Rights To, Rights, Countries, SubTitles, Dubbing,
    Sales Executive, PendingWith
"""

from sqlalchemy import (
    Column,
    String,
    Integer,
    Numeric,
    Date,
    DateTime,
    Boolean,
    Text,
)

from src.db.session import CRMBase


class CRMContract(CRMBase):
    """Maps to the CRM contracts table.

    This is the Source of Truth for rights/availability data.
    The recommendation engine reads this to build rights bitmaps.

    Column names use snake_case mapping to the CRM's actual column names.
    Adjust __tablename__ and Column names to match the real CRM table.
    """

    __tablename__ = "contracts"  # Adjust to actual CRM table name

    # --- Contract identification ---
    contract_no = Column("contract_no", String(50), primary_key=True)
    contract_name = Column("contract_name", String(500))
    contract_status = Column("contract_status", String(50))
    wbs_code = Column("wbs_code", String(100))
    reference_key = Column("reference_key", String(100))

    # --- Title information ---
    title_name = Column("title_name", String(500), nullable=False)
    from_episode = Column("from_episode", Integer)
    to_episode = Column("to_episode", Integer)
    title_type = Column("title_type", String(50))  # 'Movie', 'Series', etc.
    genre = Column("genre", String(200))

    # --- Release & language ---
    release_date = Column("release_date", Date)
    master_language = Column("master_language", String(100))

    # --- Agreement ---
    agreement_date = Column("agreement_date", Date)

    # --- Rights details ---
    rights = Column("rights", String(500))  # Type of rights (e.g., 'SVOD', 'Linear', etc.)
    countries = Column("countries", Text)  # Comma-separated or JSON of country codes/names
    subtitles = Column("subtitles", Text)  # Available subtitle languages
    dubbing = Column("dubbing", Text)  # Available dubbing languages

    # --- Rights window ---
    rights_from = Column("rights_from", Date)  # Window start
    rights_to = Column("rights_to", Date)  # Window end

    # --- Terms ---
    exclusivity = Column("exclusivity", String(50))  # 'Exclusive', 'Non-Exclusive'
    sublicencing = Column("sublicencing", String(50))
    restriction = Column("restriction", Text)
    is_multiple_runs = Column("is_multiple_runs", Boolean)
    total_run = Column("total_run", Integer)

    # --- Commercial ---
    currency_name = Column("currency_name", String(10))  # 'USD', 'INR', etc.
    total_amount = Column("total_amount", Numeric(15, 2))
    ipr = Column("ipr", Text)  # Intellectual Property Rights info (JSON metadata in real-data ingestion)

    def __repr__(self):
        return (
            f"<CRMContract(contract_no={self.contract_no!r}, "
            f"title={self.title_name!r}, "
            f"countries={self.countries!r}, "
            f"rights_from={self.rights_from}, rights_to={self.rights_to})>"
        )


class CRMDeal(CRMBase):
    """Maps to the CRM deals table.

    This is the Source of Truth for deal history.
    The recommendation engine reads this to build buyer profiles
    and to understand historical preferences.

    Column names use snake_case mapping to the CRM's actual column names.
    Adjust __tablename__ and Column names to match the real CRM table.
    """

    __tablename__ = "deals"  # Adjust to actual CRM table name

    # --- Deal identification ---
    deal_no = Column("deal_no", String(50), primary_key=True)
    deal_date = Column("deal_date", Date)

    # --- Parties ---
    territory_name = Column("territory_name", String(200))
    client = Column("client", String(300))  # Buyer name
    channel_name = Column("channel_name", String(200))  # Platform/channel

    # --- Metadata ---
    mode_of_payments = Column("mode_of_payments", String(100))
    created_by = Column("created_by", String(200))
    created_date = Column("created_date", DateTime)
    remarks = Column("remarks", Text)

    # --- Title details ---
    title = Column("title", String(500), nullable=False)
    language_name = Column("language_name", String(100))
    from_eps = Column("from_eps", Integer)
    to_eps = Column("to_eps", Integer)

    # --- Commercial ---
    rate_per_episode = Column("rate_per_episode", Numeric(15, 2))
    additional_charges = Column("additional_charges", Numeric(15, 2))
    total_duration = Column("total_duration", String(100))
    currency = Column("currency", String(10))
    total_amount = Column("total_amount", Numeric(15, 2))
    no_of_telecast = Column("no_of_telecast", Integer)

    # --- Rights ---
    exclusivity = Column("exclusivity", String(50))
    rights_from = Column("rights_from", Date)
    rights_to = Column("rights_to", Date)
    rights = Column("rights", String(500))
    countries = Column("countries", Text)
    subtitles = Column("subtitles", Text)
    dubbing = Column("dubbing", Text)

    # --- People ---
    sales_executive = Column("sales_executive", String(200))
    pending_with = Column("pending_with", String(200))

    def __repr__(self):
        return (
            f"<CRMDeal(deal_no={self.deal_no!r}, "
            f"title={self.title!r}, "
            f"client={self.client!r}, "
            f"territory={self.territory_name!r})>"
        )
