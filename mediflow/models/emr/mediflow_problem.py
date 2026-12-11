# -*- coding: utf-8 -*-
from odoo import api, fields, models


class MediflowProblem(models.Model):
    """Problem / diagnosis list item. Projects to FHIR ``Condition``."""

    _name = "mediflow.problem"
    _description = "Problem / Diagnosis"
    _inherit = ["mediflow.company.scope.mixin", "mediflow.phi.audit.mixin"]
    _order = "onset_date desc, id desc"

    name = fields.Char(string="Problem", required=True)
    patient_id = fields.Many2one("mediflow.patient", string="Patient", required=True,
                                 index=True, ondelete="cascade")
    encounter_id = fields.Many2one("mediflow.encounter", string="Medical Appointment",
                                   index=True, ondelete="set null")

    #CORREGIMOS PARA QUE EL CIE10 ORIGINAL DEPENDA DEL ICEI 10 CREADO POR NOSOTROS
    icd_code = fields.Char(string="ICD-10 Code", index=True,
                           compute="_compute_icd_code", store=True, readonly=False,
                           help="Diagnosis code for FHIR CodeableConcept output.")
    icd10_id = fields.Many2one("mediflow.icd10", string="ICD-10",
                               index=True, ondelete="restrict")
    clinical_status = fields.Selection([
        ("active", "Active"),
        ("recurrence", "Recurrence"),
        ("inactive", "Inactive"),
        ("resolved", "Resolved"),
    ], default="active", required=True)
    severity = fields.Selection([
        ("mild", "Mild"), ("moderate", "Moderate"), ("severe", "Severe"),
    ])
    onset_date = fields.Date(string="Onset")
    abatement_date = fields.Date(string="Resolved On")
    note = fields.Text()

#CORREGIMOS PARA QUE EL CIE10 ORIGINAL DEPENDA DEL ICEI 10 CREADO POR NOSOTROS
    @api.depends("icd10_id")
    def _compute_icd_code(self):
        for rec in self:
            if rec.icd10_id:
                rec.icd_code = rec.icd10_id.code