# -*- coding: utf-8 -*-
from odoo import fields, models


class MediflowAppointment(models.Model):
    """Cita de Programación de MediFlow: si el profesional es dentista, en lugar
    de iniciar una cita médica se inicia una cita odontológica (visita dental)."""

    _inherit = "mediflow.appointment"

    dental_visit_ids = fields.One2many(
        "aerya.dental.visit",
        "mediflow_appointment_id",
        string="Dental Visits",
        readonly=True,
    )
    # No se guarda: se toma del profesional de la cita
    is_dental = fields.Boolean(
        string="Dental Appointment",
        related="practitioner_id.is_dental",
        help="The practitioner is a dental practitioner.",
    )

    def action_start_dental(self):
        """Equivalente a 'Start Consultation' pero para odontología: confirma la
        cita si hace falta, crea (o reabre) la visita dental y pasa a 'En consulta'."""
        self.ensure_one()
        if self.state == "booked":
            self.transition("confirmed")
        # Una sola visita viva por cita: si ya existe se reabre, no se duplica
        visit = self.dental_visit_ids.filtered(lambda v: v.state != "cancel")[:1]
        if not visit:
            now = fields.Datetime.now()
            visit = self.env["aerya.dental.visit"].create(
                {
                    "mediflow_patient_id": self.patient_id.id,
                    "practitioner_id": self.practitioner_id.id,
                    "mediflow_appointment_id": self.id,
                    # Aerya no deja marcar 'Hecho' una visita futura
                    "date_start": min(self.start, now),
                    "duration": (self.duration or 30) / 60.0,
                    "reason": self.reason,
                    "company_id": self.company_id.id,
                }
            )
        if self.state == "confirmed":
            self.transition("in_consult")
        return {
            "type": "ir.actions.act_window",
            "res_model": "aerya.dental.visit",
            "res_id": visit.id,
            "view_mode": "form",
            "views": [(False, "form")],
            "target": "current",
        }
