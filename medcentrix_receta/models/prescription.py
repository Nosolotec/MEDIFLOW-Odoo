# -*- coding: utf-8 -*-
"""Datos de la receta para el reporte (A.M. 00031-2020, art. 6).

AJUSTE AQUÍ los nombres técnicos de los campos de MedCentrix.
Si un campo no existe en su modelo, el reporte lo deja en blanco (no falla);
la validación de obligatorios avisará antes de imprimir.
"""
import re
from datetime import datetime

from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

try:
    from num2words import num2words
except ImportError:  # num2words viene con Odoo, pero por si acaso
    num2words = None


# --- mediflow.prescription -------------------------------------------------
PRESCRIPTION_FIELDS = {
    "number": "name",                  # N.º de receta
    "date": "prescribed_date",         # Fecha de prescripción
    "patient": "patient_id",           # Paciente (Many2one)
    "doctor": "practitioner_id",       # Médico prescriptor (Many2one)
    "diagnosis_code": "diagnosis_code",  # Código CIE-10
    "diagnosis": "diagnosis",          # Descripción del diagnóstico
    "allergies": "allergies",          # Antecedentes de alergias (texto)
    "weight": "weight",                # Peso en kg (opcional)
    "warning_signs": "warning_signs",  # Signos de alarma
    "recommendations": "recommendations",  # Recomendaciones no farmacológicas
    "instructions": "note",            # Instrucciones adicionales (opcional)
    "lines": "line_ids",               # One2many a mediflow.prescription.line
}

# --- Paciente (modelo al que apunta patient_id) ----------------------------
PATIENT_FIELDS = {
    "name": "name",
    "identification": "national_id",   # Cédula / identificación
    "birthdate": "birthdate",          # Fecha de nacimiento (Date)
}

# --- Médico (modelo al que apunta doctor_id) -------------------------------
DOCTOR_FIELDS = {
    "name": "name",
    "specialty": "specialty_id",
    "acess_registry": "acess_registry",  # Registro profesional ACESS
    "phone": "mobile",                 # Teléfono de contacto permanente
}

# --- mediflow.prescription.line --------------------------------------------
LINE_FIELDS = {
    "medicine": "product_id",          # Medicamento en DCI
    "concentration": "concentration",
    "form": "pharmaceutical_form",
    "route": "route",
    "quantity": "quantity",
    "dose": "dose",                    # Incluir unidad: "1 tableta", "5 ml"
    "frequency": "frequency",          # "Cada 8 horas"
    "duration": "duration_days",       # "3 días"
}

ALLERGY_NONE_TEXT = "No refiere"


def _raw(record, fname):
    if not record or not fname or fname not in record._fields:
        return False
    return record[fname]


def _text(record, fname):
    """Valor legible de cualquier tipo de campo; '' si no existe o está vacío."""
    if not record or not fname or fname not in record._fields:
        return ""
    value = record[fname]
    if value in (False, None, ""):
        return ""
    field = record._fields[fname]
    if field.type in ("date", "datetime"):
        return value.strftime("%d/%m/%Y")
    if field.type == "selection":
        return dict(field._description_selection(record.env)).get(value, value)
    if field.type in ("float", "integer", "monetary"):
        return ("%g" % value) if value else ""
    return field.convert_to_display_name(value, record) or ""


def _qty_in_words(qty):
    if not qty:
        return ""
    if num2words is None:
        return ""
    if float(qty).is_integer():
        return num2words(int(qty), lang="es").upper()
    return num2words(qty, lang="es").upper()


def _age_text(birthdate, ref_date):
    if not birthdate:
        return "", None
    ref_date = ref_date or fields.Date.today()
    if isinstance(ref_date, datetime):
        ref_date = ref_date.date()
    if isinstance(birthdate, datetime):
        birthdate = birthdate.date()
    delta = relativedelta(ref_date, birthdate)
    years, months = delta.years, delta.months
    if years < 1:
        return "%s %s" % (months, "mes" if months == 1 else "meses"), years
    text = "%s %s" % (years, "año" if years == 1 else "años")
    if years < 5:  # Art. 6 b): años y meses en menores de 5 años
        text += " %s %s" % (months, "mes" if months == 1 else "meses")
    return text, years


class MediflowPrescription(models.Model):
    _name = "mediflow.prescription"
    _inherit = ["mediflow.prescription", "portal.mixin"]

    def _compute_access_url(self):
        super()._compute_access_url()
        for rx in self:
            rx.access_url = "/my/recetas/%s" % rx.id

    # Sin farmacia, la receta termina al firmarla: el estado interno sigue
    # siendo 'ordered' (no cambia el flujo ni los datos) pero se muestra como
    # "Recetado".
    state = fields.Selection(selection_add=[("ordered", "Recetado")])

    @api.model
    def _apply_prescribed_label(self):
        """Pone "Recetado" en todos los idiomas instalados.

        La traducción de mediflow ("Ordenado") no se sobrescribe al actualizar
        este módulo, así que se fija aquí. Se llama desde menu_views.xml en
        cada actualización.
        """
        selection = self.env.ref(
            "mediflow.selection__mediflow_prescription__state__ordered",
            raise_if_not_found=False)
        if not selection:
            return
        for lang_code, _lang_name in self.env["res.lang"].get_installed():
            selection.with_context(lang=lang_code).name = "Recetado"

    allergies = fields.Text(
        string="Antecedentes de alergias",
        compute="_compute_allergies", store=True, readonly=False,
        help="Se arma con las alergias activas de la ficha del paciente. "
             "Si no tiene, 'No refiere'. Se puede corregir a mano.",
    )

    @api.depends("patient_id.allergy_ids.name", "patient_id.allergy_ids.clinical_status")
    def _compute_allergies(self):
        for rx in self:
            names = [a.name for a in rx.patient_id.allergy_ids
                     if a.clinical_status not in ("inactive", "resolved")]
            rx.allergies = ", ".join(names) or ALLERGY_NONE_TEXT

    diagnosis_code = fields.Char(
        string="CIE-10",
        compute="_compute_diagnosis", store=True, readonly=False,
        help="Códigos CIE-10 de los problemas de la cita médica.",
    )
    diagnosis = fields.Char(
        string="Diagnóstico",
        compute="_compute_diagnosis", store=True, readonly=False,
        help="Diagnósticos de los problemas de la cita médica.",
    )

    warning_signs = fields.Text(
        string="Signos de alarma",
        help="Signos por los cuales el paciente debe acudir a urgencias o consulta "
             "(A.M. 00031-2020, art. 6).",
    )
    recommendations = fields.Text(
        string="Recomendaciones no farmacológicas",
        help="Indicaciones no medicamentosas: reposo, dieta, hidratación, etc.",
    )

    number_display = fields.Char(
        string="N.º de receta",
        compute="_compute_number_display",
        help="Número de la receta sin el prefijo (RX/año/), con 7 dígitos.",
    )

    weight = fields.Float(
        string="Peso (kg)",
        compute="_compute_weight", store=True, readonly=False,
        help="Último peso registrado en los signos vitales de la cita médica.",
    )

    @api.depends("name")
    def _compute_number_display(self):
        """Solo la numeración, a 7 dígitos: RX/2026/000012 -> 0000012."""
        for rx in self:
            found = re.search(r"(\d+)$", rx.name or "")
            rx.number_display = found.group(1).zfill(7) if found else (rx.name or "")

    @api.depends("name")
    def _compute_display_name(self):
        """En pantallas y enlaces la receta se muestra solo con su numeración."""
        super()._compute_display_name()
        for rx in self:
            if rx.name:
                rx.display_name = rx.number_display

    @api.depends("encounter_id.vital_ids.weight", "encounter_id.vital_ids.measured_at")
    def _compute_weight(self):
        for rx in self:
            vitals = rx.encounter_id.vital_ids.filtered("weight").sorted("measured_at", reverse=True)
            rx.weight = vitals[:1].weight if vitals else 0.0

    @api.depends("encounter_id.problem_ids.icd_code", "encounter_id.problem_ids.name")
    def _compute_diagnosis(self):
        for rx in self:
            problems = rx.encounter_id.problem_ids
            rx.diagnosis_code = ", ".join(filter(None, problems.mapped("icd_code")))
            rx.diagnosis = "; ".join(filter(None, problems.mapped("name")))

    def _get_establishment(self, company):
        """Establecimiento que se imprime en la receta: el de la cita médica (campo
        facility_id, que agrega medcentrix_fix) o, si no hay, el nombre de la empresa."""
        self.ensure_one()
        return _text(self.encounter_id.sudo(), "facility_id") or company.name or ""

    def get_receta_report_data(self):
        """Devuelve un dict con todo lo que imprime la receta."""
        self.ensure_one()
        P, PA, D, L = PRESCRIPTION_FIELDS, PATIENT_FIELDS, DOCTOR_FIELDS, LINE_FIELDS
        company = self.company_id if "company_id" in self._fields and self.company_id else self.env.company
        patient = _raw(self, P["patient"]) or self.env["res.partner"]
        # La cédula está restringida por grupos en la ficha; se lee con sudo para validarla y imprimirla
        patient = patient.sudo()
        doctor = _raw(self, P["doctor"]) or self.env["res.partner"]
        date_value = _raw(self, P["date"])
        birthdate = _raw(patient, PA["birthdate"])
        age_text, _years = _age_text(birthdate, date_value)

        lines = []
        for line in _raw(self, P["lines"]) or []:
            qty = _raw(line, L["quantity"])
            lines.append({
                "medicine": _text(line, L["medicine"]),
                "concentration": _text(line, L["concentration"]),
                "form": _text(line, L["form"]),
                "route": _text(line, L["route"]),
                "quantity": _text(line, L["quantity"]),
                "quantity_words": _qty_in_words(qty),
                "dose": _text(line, L["dose"]),
                "frequency": _text(line, L["frequency"]),
                "duration": _text(line, L["duration"]),
            })

        allergies = _text(self, P["allergies"])
        return {
            "company": company,
            "city": company.city or "",
            "number": self.number_display or _text(self, P["number"]),
            "date": _text(self, P["date"]),
            "establishment": self._get_establishment(company),
            "patient_name": _text(patient, PA["name"]),
            "patient_id": _text(patient, PA["identification"]),
            "age": age_text,
            "weight": _text(self, P["weight"]),
            "diagnosis_code": _text(self, P["diagnosis_code"]),
            "diagnosis": _text(self, P["diagnosis"]),
            "allergies": allergies,
            "allergies_none": allergies.strip().lower() in ("", ALLERGY_NONE_TEXT.lower(), "ninguna", "no"),
            "lines": lines,
            "warning_signs": _text(self, P["warning_signs"]),
            "recommendations": _text(self, P["recommendations"]),
            "instructions": _text(self, P["instructions"]),
            "doctor_name": _text(doctor, D["name"]),
            "doctor_specialty": _text(doctor, D["specialty"]),
            "doctor_acess": _text(doctor, D["acess_registry"]),
            "doctor_phone": _text(doctor, D["phone"]),
        }
    
    def action_preview_receta(self):
        """Abre la página de la receta en el portal (vista previa, sin validar datos)."""
        self.ensure_one()
        return {
            "type": "ir.actions.act_url",
            "url": self.get_portal_url(),
            "target": "self",
        }

    def _get_report_base_filename(self):
        """Nombre del PDF que descarga el portal."""
        self.ensure_one()
        return "Receta %s" % (self.name or self.id)
    
    def get_receta_missing_fields(self, data=None):
        """Lista de datos obligatorios (art. 6) que faltan."""
        self.ensure_one()
        d = data or self.get_receta_report_data()
        missing = []
        checks = [
            ("date", "Fecha de prescripción"),
            ("patient_name", "Apellidos y nombres del paciente"),
            ("patient_id", "Cédula/identificación del paciente"),
            ("age", "Edad del paciente (fecha de nacimiento)"),
            ("allergies", "Antecedentes de alergias (o 'No refiere')"),
            ("doctor_name", "Nombre del prescriptor"),
            ("doctor_acess", "Registro profesional ACESS del prescriptor"),
            ("doctor_phone", "Teléfono de contacto permanente del prescriptor"),
            ("warning_signs", "Signos de alarma"),
            ("recommendations", "Recomendaciones no farmacológicas"),
        ]
        for key, label in checks:
            if not d.get(key):
                missing.append(label)
        if not (d.get("diagnosis_code") or d.get("diagnosis")):
            missing.append("Diagnóstico (CIE-10)")
        if not d["lines"]:
            missing.append("Al menos un medicamento")
        line_checks = [
            ("medicine", "medicamento (DCI)"), ("concentration", "concentración"),
            ("form", "forma farmacéutica"), ("route", "vía"), ("quantity", "cantidad"),
            ("dose", "dosis"), ("frequency", "frecuencia"), ("duration", "duración"),
        ]
        for i, line in enumerate(d["lines"], start=1):
            faltan = [label for key, label in line_checks if not line.get(key)]
            if faltan:
                missing.append("Medicamento %s: falta %s" % (i, ", ".join(faltan)))
        return missing

    def _guard_order(self):
        """Antes de firmar, exige los datos obligatorios del art. 6 (A.M. 00031-2020)."""
        for rx in self:
            missing = rx.get_receta_missing_fields()
            if missing:
                raise ValidationError(_(
                    "No se puede firmar la receta %(name)s: faltan datos obligatorios "
                    "del art. 6 del A.M. 00031-2020.\n\n%(lista)s\n\n"
                    "Complételos (pestaña «Indicaciones al paciente» y medicamentos) "
                    "y firme de nuevo."
                ) % {"name": rx.name, "lista": "\n".join("  - " + m for m in missing)})
        return super()._guard_order()

class MediflowPrescriptionLine(models.Model):
    _inherit = "mediflow.prescription.line"

    concentration = fields.Char(
        string="Concentración", related="product_id.strength")
    pharmaceutical_form = fields.Selection(
        string="Forma farmacéutica", related="product_id.dosage_form")