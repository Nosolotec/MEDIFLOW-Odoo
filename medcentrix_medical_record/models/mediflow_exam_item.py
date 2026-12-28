from odoo import fields, models

EXAM_SECTIONS = [
    ("ros", "Review of Systems"),
    ("physical", "Regional Physical Exam"),
]


class MediflowExamItem(models.Model):
    """Catálogo de órganos, sistemas y regiones que se evalúan en la cita."""

    _name = "mediflow.exam.item"
    _description = "Exam Item"
    _order = "section, sequence, id"

    name = fields.Char(required=True, translate=True)
    section = fields.Selection(EXAM_SECTIONS, required=True, index=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
