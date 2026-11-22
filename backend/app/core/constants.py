"""Centralized tunable constants, weights, thresholds, and limits (§0.1 Hard Rule 8).

All algorithm parameters, multipliers, decay factors, and limits live here.
"""

# ==============================================================================
# 1. Auth & Security (§3.4, §17.1)
# ==============================================================================
PASSWORD_MIN_LENGTH = 12
LOGIN_RATE_LIMIT = "5/minute"
MAX_FAILED_LOGINS = 10
LOCKOUT_MINUTES = 15
ACCESS_TOKEN_EXPIRE_MINUTES = 15
REFRESH_TOKEN_EXPIRE_DAYS = 30
PRESIGNED_URL_EXPIRY_HOURS = 6

# Photo Upload Limits & Encoding (§8.1, §17.1)
PHOTO_MAX_BYTES = 5 * 1024 * 1024  # 5 MB
PHOTO_ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}
PHOTO_MAX_SIZE_PX = 512
PHOTO_THUMB_SIZE_PX = 128
PHOTO_WEBP_QUALITY = 75

# ==============================================================================
# 2. Pagination & Bulk Limits (§3.3, §15)
# ==============================================================================
DEFAULT_PAGE_LIMIT = 50
MAX_PAGE_LIMIT = 200
BULK_IMPORT_MAX_ROWS = 2000

# ==============================================================================
# 3. Duplicate Detection (§8.2)
# ==============================================================================
DUP_WEIGHT_NAME = 0.60
DUP_WEIGHT_UPAZILA = 0.20
DUP_WEIGHT_VILLAGE = 0.15
DUP_WEIGHT_BIRTH_YEAR = 0.05
DUP_WEIGHT_AGE = 0.05
DUP_BIRTH_YEAR_MAX_DIFF = 3
DUP_NAME_SIM_THRESHOLD = 0.50
DUP_OVERALL_SCORE_THRESHOLD = 0.55
DUP_MAX_CANDIDATES = 5

# ==============================================================================
# 4. Notes Ranking & Time-Boost (§8.5)
# ==============================================================================
BOOST_HOURS = {
    "normal": 0,
    "important": 48,
    "urgent": 120,
}

# ==============================================================================
# 5. Search (§9.1, §9.2)
# ==============================================================================
# Location search
LOCATION_TRIGRAM_THRESHOLD = 0.35
LOCATION_BEST_MATCH_LEAD = 0.10
LOCATION_BEST_MATCH_MIN_SIM = 0.50
LOCATION_PARA_VILLAGE_SIM_THRESHOLD = 0.45

# Omni search weights (§9.2)
OMNI_WEIGHT_NAME_EXACT = 10.0
OMNI_WEIGHT_NAME_SUBSTRING = 6.0
OMNI_WEIGHT_NAME_TRIGRAM = 4.0
OMNI_NAME_TRIGRAM_THRESHOLD = 0.40
OMNI_WEIGHT_PHONE_SUBSTRING = 8.0
OMNI_WEIGHT_OCCUPATION_ADDRESS = 3.0
OMNI_WEIGHT_LOCATION_NAME = 3.0
OMNI_WEIGHT_INSTITUTION_NAME = 2.0
OMNI_WEIGHT_NOTE_CONTENT = 2.0
OMNI_NOTE_CONTENT_CAP = 10.0
OMNI_WEIGHT_RELATION_NOTE = 1.5
OMNI_RELATION_NOTE_CAP = 6.0
OMNI_WEIGHT_MENTION_NOTE = 1.0
OMNI_MENTION_NOTE_CAP = 3.0
OMNI_SNIPPET_RADIUS_CHARS = 60
OMNI_MAX_SNIPPETS_PER_PERSON = 3
OMNI_TOP_PERSONS_LIMIT = 50

# ==============================================================================
# 6. Graph Engine (§10.1, §10.2)
# ==============================================================================
GRAPH_MAX_NODES_PER_RESPONSE = 300
GRAPH_MAX_BFS_DEPTH = 6
GRAPH_MAX_PATH_HOPS = 6
GRAPH_CLOSENESS_MAX_HOPS = 4
GRAPH_CACHE_TTL_SECONDS = 2.0
GRAPH_RELATION_STATUS_FACTORS = {
    "active": 1.0,
    "strained": 0.5,
    "ended": 0.0,
}

# ==============================================================================
# 7. Suggestions & Link Prediction (§11.1 - §11.4)
# ==============================================================================
# Profile suggestions (§11.1)
SUGG_CANDIDATE_POOL_LIMIT = 500
SUGG_SAME_PARA_VILLAGE = 3.0
SUGG_SAME_UPAZILA = 2.0
SUGG_SAME_DISTRICT = 1.0
SUGG_MUTUAL_AA_FACTOR = 2.5
SUGG_MUTUAL_AA_MAX = 4.0
SUGG_SAME_INSTITUTION_CURRENT = 3.0
SUGG_INSTITUTION_OVERLAP_YEARS = 1.0
SUGG_SAME_DESIGNATION_SAME_INST = 1.0
SUGG_SAME_DESIGNATION_ANY = 0.5
SUGG_SAME_FAMILY_TREE = 3.0
SUGG_CO_MENTION_WEIGHT = 0.75
SUGG_CO_MENTION_CAP = 2.25
SUGG_MIN_THRESHOLD = 2.0
SUGG_TOP_LIMIT = 20

# Family group member suggestion points (§11.2)
GROUP_SUGG_POINTS = {
    "spouse": 5,
    "parent": 5,
    "child": 5,
    "sibling": 3,
    "grandparent": 2,
    "grandchild": 2,
    "parent_in_law": 2,
    "child_in_law": 2,
    "sibling_in_law": 2,
    "other_relative": 1,
}
GROUP_SUGG_ANCHOR_MULTIPLIER = 2.0
GROUP_SUGG_EXTRA_MEMBER_POINTS = 1.0
GROUP_SUGG_TOP_LIMIT = 30
PERSON_GROUPS_TOP_LIMIT = 5

# Family inference (§11.3)
FAMILY_INF_PREMISE_ACTIVE = 1.0
FAMILY_INF_PREMISE_STRAINED = 0.8
FAMILY_INF_CONFIDENCE_THRESHOLD = 0.50
FAMILY_INF_MAX_HOPS = 3

# Secret link prediction (§11.4)
SECRET_LINK_THRESHOLD = 3.0
SECRET_LINK_AA_FACTOR = 2.5
SECRET_LINK_AA_MAX = 4.0
SECRET_LINK_CO_MENTION_WEIGHT = 1.0
SECRET_LINK_CO_MENTION_CAP = 3.0
SECRET_LINK_INSTITUTION_MAX_YEARS = 10.0
SECRET_LINK_INSTITUTION_MAX_POINTS = 3.0
SECRET_LINK_AGE_COHORT_DIFF = 3
SECRET_LINK_AGE_COHORT_POINTS = 1.0
SECRET_LINK_HOUSEHOLD_MIN_CHARS = 8
SECRET_LINK_HOUSEHOLD_POINTS = 2.5
SECRET_LINK_GROUP_INDIRECT_POINTS = 1.0

# ==============================================================================
# 8. Signed Graph, Behavioral Metrics & Dossier (§12.2, §12.3)
# ==============================================================================
ALERT_MIN_STRENGTH = 2
DOUBLE_AGENT_MIN_STRENGTH = 3
OWNER_INNER_CIRCLE_CLOSENESS = 0.30
OPPONENT_CIRCLE_CLOSENESS = 0.20
MIN_COMMUNITY_CLUSTER_SIZE = 3
COMMUNITY_COVERAGE_THRESHOLD = 0.70

# Behavioral metric confidence sample size threshold
METRIC_MIN_SAMPLE_SIZE = 3
VOLATILITY_LOOKBACK_DAYS = 365
DEFECTION_LOOKBACK_DAYS = 90
DEFECTION_THRESHOLD_SCORE = 5.0
INFLUENCE_VELOCITY_RISING_THRESHOLD = 0.15
INFLUENCE_VELOCITY_FALLING_THRESHOLD = -0.15

# Time-Pattern Analysis (§12.4)
TIME_PATTERN_MIN_NOTES = 8
SYNC_ACTIVITY_MIN_DAYS = 4
SYNC_ACTIVITY_JACCARD_THRESHOLD = 0.5
SYNC_ACTIVITY_MIN_SHARED = 3

# ==============================================================================
# 9. Decision Engine (§13.1 - §13.4)
# ==============================================================================
OWNER_CIRCLE_CLOSENESS_THRESHOLD = 0.20
ALLIANCE_OUTSIDE_CLOSENESS_THRESHOLD = 0.10
TIE_MAX_HOPS = 2
TIE_HOP2_FACTOR = 0.5
DEFAULT_RELIABILITY_NORM = 0.5

CROSSFIRE_MIN_THRESHOLD = 0.05
CROSSFIRE_TOP_LIMIT = 30
RETALIATION_LEVERAGE_DENOMINATOR = 100000.0  # BDT 100,000
RETALIATION_ALLIES_MIN_STRENGTH = 3
RETALIATION_ALLIES_SCALE = 10.0
RETALIATION_POWER_EDGE_LEVERAGE = 0.3
RETALIATION_LOW_THRESHOLD = 33.0
RETALIATION_MED_THRESHOLD = 66.0

ALLIANCE_TOP_GAINS_LIMIT = 20
ALLIANCE_INNER_CIRCLE_TIE_THRESHOLD = 0.5
ALLIANCE_LOSS_INNER_CIRCLE_FACTOR = 0.5
ALLIANCE_BUSINESS_POWER_FACTOR = 1.2
ALLIANCE_GAIN_REF_P95 = 5.0
ALLIANCE_LOSS_REF_P95 = 2.0

FINANCIAL_RADAR_DEBTS_SCALE = 3.0
FINANCIAL_RADAR_INDIRECT_FACTOR = 0.5
FINANCIAL_PAYABLES_DUE_DAYS = 14
FINANCIAL_RISK_LOW_THRESHOLD = 0.33
FINANCIAL_RISK_MED_THRESHOLD = 0.66

MEDIATOR_TOP_LIMIT = 10

# ==============================================================================
# 10. Backup & Sync (§14.1, §14.2)
# ==============================================================================
BACKUP_MAGIC = b"PGB1"
BACKUP_VERSION = 1
BACKUP_CHUNK_SIZE_BYTES = 64 * 1024  # 64 KB plaintext chunks
BACKUP_ARGON2_TIME = 3
BACKUP_ARGON2_MEMORY_KB = 64 * 1024  # 64 MB
BACKUP_ARGON2_PARALLELISM = 1
BACKUP_PASSWORD_MIN_LENGTH = 12
SYNC_PULL_DEFAULT_LIMIT = 500
SYNC_TIMESTAMP_FUTURE_CLAMP_MINUTES = 5
