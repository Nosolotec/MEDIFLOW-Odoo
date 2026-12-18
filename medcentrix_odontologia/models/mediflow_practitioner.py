# -*- coding: utf-8 -*-
from odoo import api, fields, models


class MediflowPractitioner(models.Model):
    """Agrega el rol Dentist a los profesionales de MediFlow y marca cuáles son
    odontológicos."""

    _inherit = "mediflow.practitioner"

    # Si se desinstala el módulo, los profesionales con este rol vuelven al valor por defecto
    role = fields.Selection(
        selection_add=[("dentist", "Dentist")],
        ondelete={"dentist": "set default"},
    )
    # Se guarda para poder filtrar por él en los selectores (citas médicas sin
    # dentistas, visitas dentales solo con dentistas)
    is_dental = fields.Boolean(
        string="Dental Practitioner",
        compute="_compute_is_dental",
        store=True,
        index=True,
        help="Has the Dentist role or a Dentistry specialty.",
    )

    @api.depends("role", "specialty_id.code")
    def _compute_is_dental(self):
        for rec in self:
            rec.is_dental = rec.role == "dentist" or rec.specialty_id.code == "DENTAL"
