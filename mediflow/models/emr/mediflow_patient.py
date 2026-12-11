# -*- coding: utf-8 -*-
from datetime import date
from stdnum.ec import ci
from odoo import api, fields, models, tools, _
from odoo.exceptions import ValidationError


class MediflowPatient(models.Model):
    """Patient master record. Bridges to ``res.partner`` for portal/accounting and
    projects to the FHIR ``Patient`` resource at the API boundary."""

    _name = "mediflow.patient"
    _description = "Patient"
    _inherit = [
        "mediflow.company.scope.mixin",
        "mediflow.phi.audit.mixin",
        "mediflow.state.machine.mixin",
        "mediflow.event.mixin",
        "mail.thread",
        "mail.activity.mixin",
    ]
    _order = "name"

    # ----- State machine (see docs/phase-1/07-state-machines.md §11) -----
    _sm_field = "state"
    _sm_transitions = {
        "draft": {"active"},
        "active": {"inactive", "deceased", "merged"},
        "inactive": {"active"},
    }
    _sm_terminal = {"deceased", "merged"}

    name = fields.Char(string="Full Name", compute="_compute_name", store=True, index=True)
    first_name = fields.Char(string="First Names", required=True, tracking=True)
    last_name = fields.Char(string="Last Names", required=True, tracking=True)
    mrn = fields.Char(string="MRN", required=True, copy=False, index=True,
                      default=lambda self: _("New"),
                      help="Medical Record Number, unique per clinic.")
    #agg el selector de tipo de documento de identificacion
    id_type = fields.Selection([
        ("cedula", "Cédula"),
        ("passport", "Pasaporte"),
        ("other", "Otro"),
    ], string="Document Type", default="cedula", required=True, tracking=True)
    national_id = fields.Char(string="Document Number", index=True, copy=False, groups="mediflow.group_mediflow_reception,mediflow.group_mediflow_admin")
    birthdate = fields.Date(string="Date of Birth", index=True, tracking=True)
    age = fields.Char(string="Age", compute="_compute_age")
    #Cambiamos de tipo interger a char para poder mostrar la edad en meses
    gender = fields.Selection([
        ("male", "Male"), ("female", "Female"),
        ("other", "Other"), ("unknown", "Unknown"),
    ], default="unknown", tracking=True)
    blood_group = fields.Selection([
        ("A+", "A+"), ("A-", "A-"), ("B+", "B+"), ("B-", "B-"),
        ("AB+", "AB+"), ("AB-", "AB-"), ("O+", "O+"), ("O-", "O-"),
    ])
    phone = fields.Char(index=True, tracking=True)
    mobile = fields.Char(string="Mobile", index=True, tracking=True)
    email = fields.Char(index=True, tracking=True)
    partner_id = fields.Many2one("res.partner", string="Contact", ondelete="restrict",
                                 help="Linked contact for billing and portal.")
    portal_user_id = fields.Many2one("res.users", string="Portal User", ondelete="set null")
    emergency_contact_ids = fields.One2many("res.partner", "mediflow_emergency_for_id",
                                            string="Emergency Contacts")
    encounter_ids = fields.One2many("mediflow.encounter", "patient_id", string="Medical Appointments")
    encounter_count = fields.Integer(compute="_compute_encounter_count")
    allergy_ids = fields.One2many("mediflow.allergy", "patient_id", string="Allergies")
    problem_ids = fields.One2many("mediflow.problem", "patient_id", string="Problems")
    consent_ids = fields.One2many("mediflow.consent", "patient_id", string="Consents")
    has_active_consent = fields.Boolean(compute="_compute_has_active_consent",
                                        search="_search_has_active_consent",
                                        string="Consent on File")
    merged_into_id = fields.Many2one("mediflow.patient", string="Merged Into", readonly=True)
    state = fields.Selection([
        ("draft", "Draft"),
        ("active", "Active"),
        ("inactive", "Inactive"),
        ("deceased", "Deceased"),
        ("merged", "Merged"),
    ], default="draft", required=True, tracking=True, index=True)
    deceased_date = fields.Date(string="Date of Death")

    _sql_constraints = [
        ("mrn_company_uniq", "unique(mrn, company_id)",
         "The MRN must be unique per clinic."),
    ]

    @api.depends("first_name", "last_name")
    def _compute_name(self):
        for patient in self:
            patient.name = " ".join(filter(None, [patient.last_name, patient.first_name]))

    @staticmethod
    def _split_full_name(full_name):
        """Sugiere (nombres, apellidos) desde un nombre completo en orden
        «Apellidos Nombres» (convención ecuatoriana)."""
        words = (full_name or "").split()
        if len(words) <= 1:
            return " ".join(words), ""
        if len(words) == 2:
            return words[1], words[0]
        return " ".join(words[2:]), " ".join(words[:2])

    @api.onchange("partner_id")
    def _onchange_partner_id_fill(self):
        """Al elegir un contacto, copia sus datos a la ficha."""
        partner = self.partner_id
        if not partner:
            return
        if partner.is_company:
            self.partner_id = False
            return {"warning": {
                "title": _("Contacto no válido"),
                "message": _("La ficha médica debe vincularse a una persona, "
                             "no a una empresa."),
            }}
        if partner.name:
            self.first_name, self.last_name = self._split_full_name(partner.name)
        if partner.vat:
            vat = partner.vat.strip()
            if len(vat) == 13 and vat.endswith("001"):  # RUC persona natural
                vat = vat[:10]
            self.national_id = vat
        self.phone = partner.phone or self.phone
        self.mobile = partner.mobile or self.mobile
        self.email = partner.email or self.email
        other = self.sudo().with_context(active_test=False).search([
            ("partner_id", "=", partner.id),
            ("id", "!=", self._origin.id),
        ], limit=1)
        if other:
            return {"warning": {
                "title": _("Contacto ya vinculado"),
                "message": _("Este contacto ya tiene una ficha médica (MRN %s).") % other.mrn,
            }}

    @api.depends("birthdate")
    def _compute_age(self):
        today = date.today()
        for patient in self:
            if patient.birthdate:
                bd = patient.birthdate
                years=today.year - bd.year - (
                    (today.month, today.day) < (bd.month, bd.day))
                months = (today.year - bd.year) * 12 + today.month - bd.month - (
                    today.day < bd.day)
                if years >= 1:
                    patient.age = _("%s years") % years
                elif months >= 1:
                    patient.age = _("%s months") % months
                else:
                    patient.age = _("%s days") % (today - bd).days
            else:
                patient.age = ""

    def _compute_encounter_count(self):
        data = self.env["mediflow.encounter"].read_group(
            [("patient_id", "in", self.ids)], ["patient_id"], ["patient_id"])
        mapping = {d["patient_id"][0]: d["patient_id_count"] for d in data}
        for patient in self:
            patient.encounter_count = mapping.get(patient.id, 0)

    @api.depends("consent_ids.state", "consent_ids.scope")
    def _compute_has_active_consent(self):
        for patient in self:
            patient.has_active_consent = any(
                c.state == "active" for c in patient.consent_ids)

    def _search_has_active_consent(self, operator, value):
        if operator not in ("=", "!="):
            raise ValidationError(_("Unsupported operator for consent filter."))
        with_consent = self.env["mediflow.consent"].search(
            [("state", "=", "active")]).mapped("patient_id").ids
        positive = (operator == "=" and value) or (operator == "!=" and not value)
        return [("id", "in" if positive else "not in", with_consent)]

    # La cédula de la ficha debe ser la misma que la del contacto vinculado.
    @api.constrains("partner_id", "national_id", "id_type")
    def _check_national_id_matches_partner(self):
        def _digits(value):
            return "".join(c for c in (value or "") if c.isdigit())[:10]

        for patient in self.sudo():
            if patient.id_type != "cedula" or not patient.partner_id:
                continue
            ficha, contacto = _digits(patient.national_id), _digits(patient.partner_id.vat)
            if ficha and contacto and ficha != contacto:
                raise ValidationError(_(
                    "La cédula de la ficha (%(ficha)s) no coincide con la del contacto "
                    "«%(partner)s» (%(contacto)s). Corrija una de las dos."
                ) % {"ficha": patient.national_id, "partner": patient.partner_id.name,
                     "contacto": patient.partner_id.vat})

    # Una cédula solo puede pertenecer a un paciente por clínica.
    # si ya existen duplicados en la base.
    # Un contacto solo puede tener una ficha médica por clínica.
    @api.constrains("partner_id", "company_id")
    def _check_partner_unique(self):
        for patient in self:
            if not patient.partner_id:
                continue
            duplicate = self.sudo().with_context(active_test=False).search([
                ("id", "!=", patient.id),
                ("partner_id", "=", patient.partner_id.id),
                ("company_id", "=", patient.company_id.id),
            ], limit=1)
            if duplicate:
                raise ValidationError(_(
                    "Este contacto ya tiene una ficha médica (MRN %s).") % duplicate.mrn)

#AGREGAMOS UNA VALIDACION PARA QUE NO SE ADMITA FECHAS DE NACIMIENTO FUTURAS
    @api.constrains("birthdate")
    def _check_birthdate(self):
        for patient in self:
            if patient.birthdate and patient.birthdate > date.today():
                raise ValidationError(_("Date of birth cannot be in the future."))

    # Datos mínimos de una ficha médica
    @api.constrains("national_id", "id_type")
    def _check_national_id_required(self):
        for patient in self.sudo():
            if not (patient.national_id or "").strip():
                raise ValidationError(_("El número de documento es obligatorio."))

    @api.constrains("email")
    def _check_email_format(self):
        for patient in self:
            if patient.email and not tools.email_normalize(patient.email):
                raise ValidationError(_("El correo electrónico no tiene un formato válido."))

    # La cédula debe ser válida (módulo 10 ecuatoriano).
    @api.constrains("national_id", "id_type")
    def _check_national_id(self):
        for patient in self.sudo():
            nid = patient.national_id
            if patient.id_type == "cedula" and nid and not ci.is_valid(nid):
                raise ValidationError(_("La cédula no es válida."))

    # Una cédula solo puede pertenecer a un paciente por clínica.
    @api.constrains("national_id", "id_type", "company_id")
    def _check_national_id_unique(self):
        for patient in self.sudo():
            nid = patient.national_id
            if patient.id_type != "cedula" or not nid:
                continue
            duplicate = self.sudo().with_context(active_test=False).search([
                ("id", "!=", patient.id),
                ("id_type", "=", "cedula"),
                ("national_id", "=", nid),
                ("company_id", "=", patient.company_id.id),
            ], limit=1)
            if duplicate:
                raise ValidationError(_(
                    "Ya existe un paciente con esta cédula (MRN %s).") % duplicate.mrn)

    # La ficha médica se vincula a una persona, nunca a una empresa.
    @api.constrains("partner_id")
    def _check_partner_is_person(self):
        for patient in self.sudo():
            if patient.partner_id and patient.partner_id.is_company:
                raise ValidationError(_(
                    "«%s» es una empresa. La ficha médica debe vincularse a una persona."
                ) % patient.partner_id.name)

    # ----- Sincronización con el contacto -----
    def _push_to_partner(self, vals, only_empty=False):
        """Copia al contacto los datos de la ficha.

        only_empty=True solo rellena lo que el contacto tenga vacío.
        """
        self.ensure_one()
        partner = self.partner_id.sudo()
        # Nunca se toca una empresa ni un contacto que no sea de esta ficha.
        if not partner or partner.is_company:
            return
        new = {}
        if "first_name" in vals or "last_name" in vals:
            first = vals.get("first_name", self.first_name)
            last = vals.get("last_name", self.last_name)
            name = " ".join(filter(None, [last, first]))
            if name and name != partner.name and not (only_empty and partner.name):
                new["name"] = name
        for field in ("phone", "mobile", "email"):
            if vals.get(field) and vals[field] != partner[field] \
                    and not (only_empty and partner[field]):
                new[field] = vals[field]
        id_type = vals.get("id_type", self.id_type)
        if vals.get("national_id") and id_type == "cedula" \
                and vals["national_id"] != partner.vat \
                and not (only_empty and partner.vat):
            new["vat"] = vals["national_id"]
            tipo = self.env.ref("l10n_ec.ec_dni", raise_if_not_found=False)
            if tipo and "l10n_latam_identification_type_id" in partner._fields:
                new["l10n_latam_identification_type_id"] = tipo.id
        if new:
            partner.with_context(mediflow_no_sync=True).write(new)

    def write(self, vals):
        sync_keys = {"first_name", "last_name", "phone", "mobile", "email",
                     "national_id", "id_type"}
        sync = not self.env.context.get("mediflow_no_sync")
        # Una ficha que ya salió de borrador no puede cambiar de contacto:
        # arrastraría la identidad de otra persona sobre el historial clínico.
        if vals.get("partner_id") and sync:
            for patient in self:
                if patient.partner_id and patient.partner_id.id != vals["partner_id"] \
                        and (patient.state != "draft" or vals.get("state", "draft") != "draft"):
                    raise ValidationError(_(
                        "La ficha «%(ficha)s» ya no está en borrador, así que no se puede "
                        "cambiar su contacto: se perderían los datos del paciente actual. "
                        "Cree una ficha nueva para la otra persona."
                    ) % {"ficha": patient.display_name})
        # Si en este guardado cambia el contacto, no se le escribe nada:
        # solo se vincula, y después se rellena lo que tenga vacío.
        if sync and "partner_id" not in vals and sync_keys & set(vals):
            for patient in self:
                patient._push_to_partner(vals)
        res = super().write(vals)
        if sync and vals.get("partner_id"):
            for patient in self:
                patient._push_to_partner({
                    "first_name": patient.first_name,
                    "last_name": patient.last_name,
                    "phone": patient.phone,
                    "mobile": patient.mobile,
                    "email": patient.email,
                    "national_id": patient.national_id,
                    "id_type": patient.id_type,
                }, only_empty=True)
        return res
    
    @api.model_create_multi
    def create(self, vals_list):
        Partner = self.env["res.partner"]
        for vals in vals_list:
            company_id = vals.get("company_id") or self.env.company.id
            if vals.get("mrn", _("New")) == _("New"):
                seq = self.env["ir.sequence"].with_company(company_id)
                vals["mrn"] = seq.next_by_code("mediflow.patient.mrn") or _("New")

            # Si no eligieron contacto: reutiliza uno con la misma cédula
            # (de esta clínica o sin empresa) o crea uno nuevo.
            if not vals.get("partner_id"):
                nid = vals.get("national_id")
                partner = nid and Partner.search([
                    "|", ("vat", "=", nid), ("vat", "=", nid + "001"),
                    ("is_company", "=", False),
                    ("company_id", "in", [False, company_id]),
                ], limit=1)
                if not partner:
                    full_name = " ".join(filter(None, [
                        vals.get("last_name"), vals.get("first_name")]))
                    datos = {
                        "name": full_name,
                        "phone": vals.get("phone"),
                        "mobile": vals.get("mobile"),
                        "email": vals.get("email"),
                        "vat": nid,
                    }
                    tipo = self.env.ref("l10n_ec.ec_dni", raise_if_not_found=False)
                    if tipo and vals.get("id_type") == "cedula" \
                            and "l10n_latam_identification_type_id" in Partner._fields:
                        datos["l10n_latam_identification_type_id"] = tipo.id
                    partner = Partner.create(datos)
                vals["partner_id"] = partner.id

        patients = super().create(vals_list)
        # Completa en el contacto los datos que tenga vacíos
        for patient in patients:
            patient._push_to_partner({
                "first_name": patient.first_name,
                "last_name": patient.last_name,
                "phone": patient.phone,
                "mobile": patient.mobile,
                "email": patient.email,
                "national_id": patient.national_id,
                "id_type": patient.id_type,
            }, only_empty=True)
        return patients

    # ----- Actions -----
    def action_activate(self):
        self.transition("active")

    def action_set_inactive(self):
        self.transition("inactive")

    def action_view_encounters(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Medical Appointments"),
            "res_model": "mediflow.encounter",
            "view_mode": "list,form",
            "domain": [("patient_id", "=", self.id)],
            "context": {"default_patient_id": self.id},
        }
