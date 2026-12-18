# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.exceptions import UserError


class DentalPlanItem(models.Model):
    """Al realizar un tratamiento del plan se crea el cargo en MediFlow."""

    _inherit = "aerya.dental.plan.item"

    # Paciente y dentista de MediFlow, tomados del plan (para listas y búsquedas)
    mediflow_patient_id = fields.Many2one(
        related="plan_id.mediflow_patient_id", store=True, index=True, string="Patient"
    )
    practitioner_id = fields.Many2one(
        related="plan_id.practitioner_id", store=True, index=True, string="Dentist"
    )
    charge_item_id = fields.Many2one(
        "mediflow.charge.item",
        string="Charge",
        readonly=True,
        copy=False,
        ondelete="set null",
        help="MediFlow charge created when the treatment was done.",
    )

    @api.depends("charge_item_id.invoice_id.state")
    def _compute_invoiced(self):
        """Facturado también cuando el cargo de MediFlow del tratamiento ya tiene
        una factura (que no esté cancelada), además de la lógica de Aerya."""
        super()._compute_invoiced()
        for rec in self:
            invoice = rec.sudo().charge_item_id.invoice_id
            if invoice and invoice.state != "cancel":
                rec.invoiced = True

    def _perform(self, visit, day):
        """Tras poner el hallazgo en el odontograma (lógica de Aerya), crea un
        único cargo de MediFlow para este tratamiento."""
        res = super()._perform(visit, day)
        self._create_charge(visit)
        return res

    def _create_charge(self, visit):
        self.ensure_one()
        # Un solo cargo por tratamiento
        if self.charge_item_id:
            return
        patient = visit.mediflow_patient_id or self.env["mediflow.patient"].sudo().search(
            [("partner_id", "=", self.patient_id.id)], limit=1
        )
        if not patient:
            raise UserError(
                self.env._(
                    "%s has no MediFlow patient: the treatment cannot be billed.",
                    self.patient_id.display_name,
                )
            )
        item = self.sudo()
        master = item.procedure_id._get_charge_master()
        # El cargo de MediFlow no tiene descuento: se factura el precio neto
        net_price = item.company_id.currency_id.round(
            item.price_unit * (1 - item.discount / 100.0)
        )
        charge = (
            self.env["mediflow.charge.item"]
            .sudo()
            .capture(
                patient=patient,
                name=item.name,
                unit_price=net_price,
                category="procedure",
                quantity=item.quantity,
                source_model=self._name,
                source_res_id=item.id,
                charge_master=master,
                company=item.company_id,
            )
        )
        charge.dental_visit_id = visit
        item.charge_item_id = charge
