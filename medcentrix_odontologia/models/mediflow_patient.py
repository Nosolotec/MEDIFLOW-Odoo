from odoo import fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.aerya_dental_practice.models.guard import GROUPS, PRICE_GROUPS


class MediflowPatient(models.Model):
    """Pestaña Dental en la ficha del paciente.

    Los datos dentales los guarda Aerya en el contacto (res.partner) del paciente.
    Aquí se muestran y se editan desde la ficha MediFlow mediante campos
    relacionados, así se registran en un solo lugar y quedan vinculados al contacto.
    """

    _inherit = "mediflow.patient"

    dental_patient = fields.Boolean(
        related="partner_id.dental_patient", readonly=False, groups=GROUPS
    )
    dental_birthdate = fields.Date(
        related="partner_id.dental_birthdate", readonly=False, groups=GROUPS
    )
    dental_dentist_id = fields.Many2one(
        related="partner_id.dental_dentist_id", readonly=False, groups=GROUPS
    )
    dental_alerts = fields.Text(
        related="partner_id.dental_alerts", readonly=False, groups=GROUPS
    )
    dental_payer = fields.Selection(
        related="partner_id.dental_payer", readonly=False, groups=PRICE_GROUPS
    )
    dental_insurer_id = fields.Many2one(
        related="partner_id.dental_insurer_id", readonly=False, groups=PRICE_GROUPS
    )
    dental_insurer_share = fields.Float(
        related="partner_id.dental_insurer_share", readonly=False, groups=PRICE_GROUPS
    )
    dental_insurance_number = fields.Char(
        related="partner_id.dental_insurance_number",
        readonly=False,
        groups=PRICE_GROUPS,
    )

    # Campo ficticio que solo sirve para pintar el widget del odontograma de Aerya
    dental_chart = fields.Char(compute="_compute_dental_chart")

    def _compute_dental_chart(self):
        for rec in self:
            rec.dental_chart = False

    def dental_chart_info(self):
        """Lo llama el widget del odontograma: devuelve el contacto del paciente,
        que es donde Aerya guarda los hallazgos."""
        self.ensure_one()
        if not any(self.env.user.has_group(g) for g in GROUPS.split(",")):
            raise AccessError(
                self.env._("The dental chart is for the dental practice team.")
            )
        if not self.partner_id:
            raise UserError(
                self.env._("The patient has no linked contact; the chart cannot be used.")
            )
        return {
            "patient_id": self.partner_id.id,
            "visit_id": False,
            "day": fields.Date.to_string(fields.Date.context_today(self)),
            "fixed_day": False,
        }
