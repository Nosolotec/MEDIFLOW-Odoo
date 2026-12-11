# -*- coding: utf-8 -*-
from odoo import _, fields, models


class MediflowEncounter(models.Model):
    _inherit = "mediflow.encounter"

    prescription_ids = fields.One2many(
        "mediflow.prescription", "encounter_id", string="Prescriptions")
    prescription_count = fields.Integer(compute="_compute_prescription_count")

    def _compute_prescription_count(self):
        for rec in self:
            rec.prescription_count = len(rec.prescription_ids)

    def action_view_prescriptions(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Prescriptions"),
            "res_model": "mediflow.prescription",
            "view_mode": "list,form",
            "domain": [("encounter_id", "=", self.id)],
            "context": {
                "default_encounter_id": self.id,
                "default_patient_id": self.patient_id.id,
                "default_practitioner_id": self.practitioner_id.id,
            },
        }