from decimal import Decimal

# Fee split for Play-to-8 challans: 70% to teachers pool, 30% to academy
TEACHER_FEE_SHARE = Decimal("0.70")
ACADEMY_FEE_SHARE = Decimal("0.30")

# Same split applies to 9th–12th / 2nd Year section: 30% academy, 70% to teachers
# (Used for display on salary report; teacher amounts are still subject-wise % of their share.)

# Fixed portion of a higher-section student's monthly fee that belongs to the Arts subject
ARTS_SUBJECT_NAME = "Arts"
ARTS_SUBJECT_FEE = Decimal("500.00")
