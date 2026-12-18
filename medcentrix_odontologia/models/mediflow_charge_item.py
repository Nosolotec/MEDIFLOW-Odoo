# -*- coding: utf-8 -*-
from odoo import fields, models


class MediflowChargeItem(models.Model):
    """Enlaza el cargo de MediFlow con la cita odontológica donde se generó."""

    _inherit = "mediflow.charge.item"

    dental_visit_id = fields.Many2one(
        "aerya.dental.visit",
        string="Dental Appointment",
        index=True,
        copy=False,
        ondelete="set null",
    )
