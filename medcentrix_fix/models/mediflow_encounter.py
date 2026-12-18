# -*- coding: utf-8 -*-
from odoo import fields, models


class MediflowEncounter(models.Model):
    _inherit = "mediflow.encounter"

    facility_id = fields.Many2one(
        "mediflow.facility",
        string="Medical Establishment",
        default=lambda self: self.env["mediflow.facility"]._default_facility(),
        index=True,
        ondelete="restrict",
        help="Medical establishment where the appointment takes place; it is printed on the prescription.",
    )
