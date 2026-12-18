# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.exceptions import UserError

from .bridge import PRACTITIONER_DOMAIN, bridge_vals


class DentalVisit(models.Model):
    """Puente entre la visita dental de Aerya y MediFlow.

    La visita de Aerya trabaja con un contacto (res.partner) y un usuario
    (res.users). Aquí se agregan el paciente y el profesional de MediFlow, y
    de ellos se derivan el contacto y el usuario que Aerya necesita.
    """

    _inherit = "aerya.dental.visit"
    # Se puede buscar la cita por su código (DEN/...) además del nombre de Aerya
    _rec_names_search = ["code", "name"]

    @api.depends("code", "name")
    def _compute_display_name(self):
        """Muestra el código (DEN/2026/000001) donde se nombra la cita: recetas,
        migas de pan y selectores, igual que ENC/ en las citas médicas. Las visitas
        sin código conservan el nombre de Aerya."""
        for rec in self:
            rec.display_name = rec.code or rec.name

    code = fields.Char(
        string="Dental Appointment",
        readonly=True,
        copy=False,
        index=True,
        help="Appointment code. Visits created before this module have none.",
    )
    mediflow_patient_id = fields.Many2one(
        "mediflow.patient",
        string="Patient",
        index=True,
        ondelete="restrict",
        tracking=True,
        help="MediFlow patient. The contact used by the dental chart is taken from it.",
    )
    # Establecimiento médico donde se atiende la cita; se imprime en la receta
    facility_id = fields.Many2one(
        "mediflow.facility",
        string="Medical Establishment",
        default=lambda self: self.env["mediflow.facility"]._default_facility(),
        index=True,
        ondelete="restrict",
        tracking=True,
    )
    practitioner_id = fields.Many2one(
        "mediflow.practitioner",
        string="Dentist",
        index=True,
        ondelete="restrict",
        tracking=True,
        # Solo profesionales odontológicos
        domain=PRACTITIONER_DOMAIN,
        help="MediFlow practitioner. A login user is not required.",
    )

    # Cita de Programación (agenda de MediFlow) de la que nace la visita
    mediflow_appointment_id = fields.Many2one(
        "mediflow.appointment",
        string="Appointment",
        index=True,
        copy=False,
        readonly=True,
        ondelete="set null",
        help="Appointment of the MediFlow schedule this visit comes from.",
    )

    # Estado para mostrar: las 3 fases de la cita médica (Planificada / En curso /
    # Hecha). No se guarda ni toca el estado de Aerya, de cuya lógica depende todo.
    progress_state = fields.Selection(
        [
            ("planned", "Planned"),
            ("in_progress", "In Progress"),
            ("done", "Done"),
            ("missed", "Patient Missed"),
            ("cancel", "Cancelled"),
        ],
        string="Progress",
        compute="_compute_progress_state",
    )
    prescription_ids = fields.One2many(
        "mediflow.prescription", "dental_visit_id", string="Prescriptions"
    )
    prescription_count = fields.Integer(compute="_compute_prescription_count")

    @api.depends("state", "mediflow_appointment_id.state")
    def _compute_progress_state(self):
        for rec in self:
            if rec.state == "planned" and rec.mediflow_appointment_id.state == "in_consult":
                rec.progress_state = "in_progress"
            else:
                rec.progress_state = rec.state

    @api.depends("prescription_ids")
    def _compute_prescription_count(self):
        for rec in self:
            rec.prescription_count = len(rec.prescription_ids)

    def action_view_prescriptions(self):
        """Recetas de esta cita odontológica (igual que en la cita médica)."""
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Prescriptions"),
            "res_model": "mediflow.prescription",
            "view_mode": "list,form",
            "domain": [("dental_visit_id", "=", self.id)],
            "context": {
                "default_dental_visit_id": self.id,
                "default_patient_id": self.mediflow_patient_id.id,
                "default_practitioner_id": self.practitioner_id.id,
            },
        }

    # Fecha de fin editable: Aerya la calcula (inicio + duración); con el inverse, al
    # editarla se recalcula la duración, que es lo que Aerya sigue usando por debajo.
    date_end = fields.Datetime(inverse="_inverse_date_end", readonly=False)

    def _inverse_date_end(self):
        for rec in self:
            if not rec.date_end or not rec.date_start:
                continue
            hours = (rec.date_end - rec.date_start).total_seconds() / 3600.0
            if hours <= 0:
                raise UserError(self.env._("The end date must be after the start date."))
            if abs(hours - rec.duration) > 1e-6:
                rec.duration = hours

    @api.onchange("date_end")
    def _onchange_date_end(self):
        """Mantiene la duración al día en pantalla, para que al cambiar la fecha de
        inicio se conserve la longitud que el usuario eligió."""
        if self.date_end and self.date_start:
            hours = (self.date_end - self.date_start).total_seconds() / 3600.0
            if hours > 0:
                self.duration = hours

    # ------------------------------------------------------------ facturación
    # Cargos de MediFlow generados al realizar tratamientos en esta cita
    charge_item_ids = fields.One2many(
        "mediflow.charge.item", "dental_visit_id", string="Charges", readonly=True
    )
    draft_charge_count = fields.Integer(compute="_compute_billing")
    invoice_count = fields.Integer(compute="_compute_billing")

    @api.depends("charge_item_ids.state", "charge_item_ids.invoice_id")
    def _compute_billing(self):
        for rec in self:
            charges = rec.sudo().charge_item_ids
            rec.draft_charge_count = len(charges.filtered(lambda c: c.state == "draft"))
            rec.invoice_count = len(charges.invoice_id)

    def action_create_invoice(self):
        """Una sola factura con los cargos pendientes de esta cita (flujo de MediFlow)."""
        self.ensure_one()
        charges = self.charge_item_ids.filtered(lambda c: c.state == "draft")
        if not charges:
            raise UserError(self.env._("There are no pending charges to invoice."))
        if not self.mediflow_patient_id:
            raise UserError(
                self.env._("This appointment has no MediFlow patient to invoice.")
            )
        invoice = self.env["account.move"].create_from_charges(
            patient=self.mediflow_patient_id, charges=charges
        )
        return self._open_invoices(invoice)

    def action_view_invoices(self):
        self.ensure_one()
        return self._open_invoices(self.sudo().charge_item_ids.invoice_id)

    def _open_invoices(self, invoices):
        action = {
            "type": "ir.actions.act_window",
            "name": self.env._("Invoices"),
            "res_model": "account.move",
        }
        if len(invoices) == 1:
            action.update(res_id=invoices.id, view_mode="form", views=[(False, "form")])
        else:
            action.update(domain=[("id", "in", invoices.ids)], view_mode="list,form")
        return action

    # ------------------------------------------------------------ agenda
    def _sync_event(self):
        """Aerya crea un evento en el calendario estándar de Odoo. Aquí se anula:
        la agenda es la de MediFlow (Programación), para no tener dos agendas."""
        return

    def action_done(self):
        """Al terminar la visita, la cita de Programación pasa a Completada."""
        res = super().action_done()
        for rec in self.filtered(lambda v: v.state == "done"):
            appointment = rec.mediflow_appointment_id
            if appointment.state == "in_consult":
                appointment.transition("completed")
        return res

    # ------------------------------------------------------------ derivación
    @api.model_create_multi
    def create(self, vals_list):
        vals_list = [bridge_vals(self.env, vals) for vals in vals_list]
        for vals in vals_list:
            # Código de la cita (DEN/año/número), como el ENC/ de las citas médicas
            if not vals.get("code"):
                vals["code"] = self.env["ir.sequence"].next_by_code(
                    "medcentrix.dental.visit"
                )
        return super().create(vals_list)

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
