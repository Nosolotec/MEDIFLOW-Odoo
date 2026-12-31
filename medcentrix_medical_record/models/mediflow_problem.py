from odoo import fields, models


class MediflowProblem(models.Model):
    _inherit = "mediflow.problem"

    # Punto 10 del requerimiento: tipo de diagnóstico, opcional
    diagnosis_type = fields.Selection(
        [("presumptive", "Presumptive"), ("definitive", "Definitive")],
        string="Diagnosis Type",
    )
