# -*- coding: utf-8 -*-
from odoo import api, models
from odoo.exceptions import UserError


class ReportRecetaMedica(models.AbstractModel):
    _name = "report.medcentrix_receta.report_receta"
    _description = "Receta médica (A.M. 00031-2020)"

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self.env["mediflow.prescription"].browse(docids)
        recetas = {}
        errores = []
        for doc in docs:
            info = doc.get_receta_report_data()
            missing = doc.get_receta_missing_fields(info)
            if missing:
                errores.append("Receta %s:\n  - %s" % (info["number"] or doc.id, "\n  - ".join(missing)))
            recetas[doc.id] = info
        if errores and not self.env.context.get("receta_vista_previa"):
            raise UserError(
                "No se puede imprimir: faltan datos obligatorios del art. 6 "
                "del A.M. 00031-2020.\n\n" + "\n\n".join(errores)
            )
        return {
            "doc_ids": docids,
            "doc_model": "mediflow.prescription",
            "docs": docs,
            "recetas": recetas,
            "responsive": bool(self.env.context.get("receta_responsive")),
        }