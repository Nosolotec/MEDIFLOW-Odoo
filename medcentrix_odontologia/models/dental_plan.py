# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.exceptions import UserError

from .bridge import PRACTITIONER_DOMAIN, bridge_vals


class DentalPlan(models.Model):
    """Plan de tratamiento: paciente y dentista de MediFlow, y facturación por MediFlow."""

    _inherit = "aerya.dental.plan"

    mediflow_patient_id = fields.Many2one(
        "mediflow.patient",
        string="Patient",
        index=True,
        ondelete="restrict",
        tracking=True,
        help="MediFlow patient. The contact used by the plan is taken from it.",
    )
    practitioner_id = fields.Many2one(
        "mediflow.practitioner",
        string="Dentist",
        index=True,
        ondelete="restrict",
        tracking=True,
        domain=PRACTITIONER_DOMAIN,
        help="MediFlow practitioner. A login user is not required.",
    )

    @api.model_create_multi
    def create(self, vals_list):
        return super().create([bridge_vals(self.env, vals) for vals in vals_list])

    def write(self, vals):
        return super().write(bridge_vals(self.env, vals))

    # Para que la pantalla muestre el contacto y el usuario al escoger
    @api.onchange("mediflow_patient_id")
    def _onchange_mediflow_patient_id(self):
        if self.mediflow_patient_id.partner_id:
            self.patient_id = self.mediflow_patient_id.partner_id

    @api.onchange("practitioner_id")
    def _onchange_practitioner_id(self):
        if self.practitioner_id.user_id:
            self.dentist_id = self.practitioner_id.user_id

    def action_invoice(self):
        raise UserError(
            self.env._(
                "Dental treatments are billed through MediFlow: open the dental "
                "appointment and use Create Invoice."
            )
        )
