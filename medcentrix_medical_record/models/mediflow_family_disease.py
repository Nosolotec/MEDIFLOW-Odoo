from odoo import fields, models


class MediflowFamilyDisease(models.Model):
    """Catálogo de enfermedades para los antecedentes familiares."""

    _name = "mediflow.family.disease"
    _description = "Family History Disease"
    _order = "sequence, name"

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ("name_unique", "unique(name)", "This disease already exists in the catalog."),
    ]
