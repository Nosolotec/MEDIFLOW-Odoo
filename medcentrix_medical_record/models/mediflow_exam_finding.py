from odoo import api, fields, models

# CP: con evidencia de patología (se describe). SP: sin evidencia de
# patología (no se describe). Sin marcar equivale a N/A.
WITH_PATHOLOGY = "with_pathology"


class MediflowExamFinding(models.Model):
    """Resultado de un órgano, sistema o región en una cita médica."""

    _name = "mediflow.exam.finding"
    _description = "Exam Finding"
    _order = "section, sequence, id"

    encounter_id = fields.Many2one(
        "mediflow.encounter", string="Medical Appointment",
        required=True, index=True, ondelete="cascade")
    item_id = fields.Many2one(
        "mediflow.exam.item", string="Organs and Systems",
        required=True, ondelete="restrict")
    section = fields.Selection(related="item_id.section", store=True, index=True)
    sequence = fields.Integer(related="item_id.sequence", store=True)
    result = fields.Selection(
        [(WITH_PATHOLOGY, "CP"), ("without_pathology", "SP")],
        help="CP: with evidence of pathology, describe it. "
             "SP: without evidence of pathology. Empty: not applicable.")
    description = fields.Text()

    _sql_constraints = [
        ("encounter_item_unique", "unique(encounter_id, item_id)",
         "Each item can be evaluated only once per medical appointment."),
    ]

    @api.onchange("result")
    def _onchange_result(self):
        if self.result != WITH_PATHOLOGY:
            self.description = False

    # La descripción solo aplica con CP: si no, se limpia al guardar.
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("result") != WITH_PATHOLOGY:
                vals["description"] = False
        return super().create(vals_list)

    def write(self, vals):
        res = super().write(vals)
        if "result" in vals or "description" in vals:
            to_clear = self.filtered(
                lambda finding: finding.result != WITH_PATHOLOGY
                and finding.description)
            if to_clear:
                super(MediflowExamFinding, to_clear).write({"description": False})
        return res
