import logging

from odoo import Command, api, fields, models

_logger = logging.getLogger(__name__)

# Permiso provisional: el requerimiento habla de los perfiles médico,
# enfermero y administrador. El grupo de enfermería los incluye a todos
# por herencia (enfermería ⊂ médico ⊂ gerente ⊂ administrador).
# Se ajustará cuando el equipo funcional defina el acceso de recepción.
CLINICAL_GROUPS = "mediflow.group_mediflow_nurse"

# Mismas opciones que la «Definición étnica» de Empleados
# (elipsys_l10n_ec_hr_base), con claves en inglés y sin depender de RR. HH.
ETHNIC_IDENTIFICATION = [
    ("mestizo", "Mestizo"),
    ("white", "White"),
    ("indigenous", "Indigenous"),
    ("montubio", "Montubio"),
    ("mulatto", "Mulatto"),
    ("black", "Black"),
    ("afro_ecuadorian", "Afro-Ecuadorian/Afro-descendant"),
    ("other", "Other"),
]

# Mismas opciones que el «Nivel de estudios» estándar de Empleados.
EDUCATION_LEVEL = [
    ("graduate", "Graduate"),
    ("bachelor", "Bachelor"),
    ("master", "Master"),
    ("doctor", "Doctor"),
    ("other", "Other"),
]

# Campos del contacto de emergencia que se pueden escribir desde la ficha.
# Cualquier otro dato del contacto sigue las reglas normales de Contactos.
EMERGENCY_CONTACT_FIELDS = {
    "name", "emergency_relationship", "phone", "mobile", "email",
    "function", "street",
}


class MediflowPatient(models.Model):
    _inherit = "mediflow.patient"

    # ----- Datos personales compartidos con el contacto (punto 1) -----
    # Estado civil y nacionalidad no se guardan en la ficha: se leen y se
    # escriben en el contacto, así ficha y contacto siempre coinciden.
    civil_status_id = fields.Many2one(
        "res.partner.civil.status", string="Civil Status",
        compute="_compute_partner_personal_data",
        inverse="_inverse_partner_personal_data")
    nationality_id = fields.Many2one(
        "res.country", string="Nationality",
        compute="_compute_partner_personal_data",
        inverse="_inverse_partner_personal_data")

    # ----- Nacimiento (punto 2) -----
    birth_place = fields.Char(string="Place of Birth")
    birth_state_id = fields.Many2one(
        "res.country.state", string="Birth Province",
        domain="[('country_id.code', '=', 'EC')]")
    birth_city_id = fields.Many2one(
        "res.city", string="Birth Canton",
        domain="[('state_id', '=?', birth_state_id)]")
    birth_parish_id = fields.Many2one(
        "l10n.ec.parish", string="Birth Parish",
        domain="[('city_id', '=?', birth_city_id)]")

    # ----- Residencia (punto 3) -----
    # La dirección es la del contacto: se lee y se escribe en él.
    residence_street = fields.Char(
        string="Main Street", compute="_compute_residence_address",
        inverse="_inverse_residence_address")
    residence_street2 = fields.Char(
        string="Secondary Street", compute="_compute_residence_address",
        inverse="_inverse_residence_address")
    residence_state_id = fields.Many2one(
        "res.country.state", string="Residence Province",
        compute="_compute_residence_address", inverse="_inverse_residence_address",
        domain="[('country_id.code', '=', 'EC')]")
    residence_city_id = fields.Many2one(
        "res.city", string="Residence Canton",
        compute="_compute_residence_address", inverse="_inverse_residence_address",
        domain="[('state_id', '=?', residence_state_id)]")
    residence_parish_id = fields.Many2one(
        "l10n.ec.parish", string="Residence Parish",
        compute="_compute_residence_address", inverse="_inverse_residence_address",
        domain="[('city_id', '=?', residence_city_id)]")
    # Barrio y referencia son propios de la ficha
    neighborhood = fields.Char(string="Neighborhood")
    residence_reference = fields.Char(string="Residence Reference")

    # ----- Antecedentes (punto 6) -----
    personal_history = fields.Text(
        string="Personal History", groups=CLINICAL_GROUPS)
    family_disease_ids = fields.Many2many(
        "mediflow.family.disease",
        relation="medcentrix_patient_family_disease_rel",
        column1="patient_id", column2="disease_id",
        string="Family History", groups=CLINICAL_GROUPS)

    # ----- Datos adicionales (punto 4 del requerimiento) -----
    ethnic_identification = fields.Selection(
        ETHNIC_IDENTIFICATION, string="Ethnic Self-Identification",
        groups=CLINICAL_GROUPS)
    ethnic_nationality = fields.Char(
        string="Ethnic Nationality", groups=CLINICAL_GROUPS)
    ethnic_people = fields.Char(string="People", groups=CLINICAL_GROUPS)
    education_level = fields.Selection(
        EDUCATION_LEVEL, string="Education Level", groups=CLINICAL_GROUPS)
    education_level_status = fields.Char(
        string="Education Level Status", groups=CLINICAL_GROUPS)
    workplace_type = fields.Char(
        string="Workplace Type", groups=CLINICAL_GROUPS)
    occupation = fields.Char(
        string="Main Occupation/Profession", groups=CLINICAL_GROUPS,
        help="Copied to the Job Position of the patient's contact.")
    primary_health_insurance = fields.Char(
        string="Primary Health Insurance", groups=CLINICAL_GROUPS)
    secondary_health_insurance = fields.Char(
        string="Secondary Health Insurance", groups=CLINICAL_GROUPS)
    government_bonus_type = fields.Char(
        string="Government Bonus Type", groups=CLINICAL_GROUPS)
    # Selección y no booleano: el campo es opcional y debe poder
    # quedar vacío, distinto de «No».
    has_disability = fields.Selection(
        [("yes", "Yes"), ("no", "No")], string="Has Disability?",
        groups=CLINICAL_GROUPS)

    # ----- Sincronización con el contacto -----
    def _push_occupation_to_partner(self, only_empty=False):
        """Copia la ocupación de la ficha al «Puesto de trabajo» del contacto.

        Sigue el mismo criterio que _push_to_partner de mediflow: nunca toca
        una empresa, no borra el dato del contacto si la ficha queda vacía y,
        con only_empty=True, solo rellena lo que el contacto tenga vacío.
        """
        for patient in self.sudo():
            partner = patient.partner_id
            occupation = patient.occupation
            if not partner or partner.is_company or not occupation:
                continue
            if occupation == partner.function or (only_empty and partner.function):
                continue
            partner.with_context(mediflow_no_sync=True).write(
                {"function": occupation})

    # ----- Contactos de emergencia -----
    def _write_emergency_contacts(self, commands):
        """Aplica los cambios de la lista de contactos de emergencia.

        Recepción, enfermería y médicos no tienen permiso para crear ni editar
        Contactos. Si el usuario puede editar la ficha, los contactos de
        emergencia se escriben con permisos elevados, pero solo para crear,
        editar o quitar contactos de esta ficha y solo con los campos de la
        lista. Cualquier otro cambio sigue las reglas normales de Contactos.
        Quitar un contacto lo desvincula de la ficha sin borrarlo, porque puede
        estar usado en otros documentos (por ejemplo, en el punto de venta).
        """
        self.ensure_one()
        commands = [
            Command.unlink(cmd[1]) if cmd[0] == Command.DELETE else cmd
            for cmd in commands
        ]
        current = set(self.sudo().emergency_contact_ids.ids)
        elevated = True
        for cmd in commands:
            if cmd[0] == Command.CREATE:
                elevated &= set(cmd[2] or {}) <= EMERGENCY_CONTACT_FIELDS
            elif cmd[0] == Command.UPDATE:
                elevated &= cmd[1] in current \
                    and set(cmd[2] or {}) <= EMERGENCY_CONTACT_FIELDS
            elif cmd[0] == Command.UNLINK:
                elevated &= cmd[1] in current
            else:
                elevated = False
        if not elevated:
            return super().write({"emergency_contact_ids": commands})
        self.check_access("write")
        # Contactos no admite comandos con permisos elevados a través de la
        # ficha (_allow_sudo_commands), así que se aplican directamente.
        Partner = self.env["res.partner"].sudo()
        for cmd in commands:
            if cmd[0] == Command.CREATE:
                Partner.create(dict(cmd[2], mediflow_emergency_for_id=self.id))
            elif cmd[0] == Command.UPDATE:
                Partner.browse(cmd[1]).write(cmd[2])
            else:
                Partner.browse(cmd[1]).write({"mediflow_emergency_for_id": False})
        return True

    # ----- Datos personales compartidos con el contacto -----
    def _get_sync_partner(self):
        """Contacto con el que se sincroniza la ficha (nunca una empresa)."""
        self.ensure_one()
        partner = self.sudo().partner_id
        return partner if not partner.is_company else partner.browse()

    @api.depends("partner_id.civil_status_id", "partner_id.nationality_id")
    def _compute_partner_personal_data(self):
        for patient in self:
            partner = patient._get_sync_partner()
            patient.civil_status_id = partner.civil_status_id
            patient.nationality_id = partner.nationality_id

    def _inverse_partner_personal_data(self):
        for patient in self:
            partner = patient._get_sync_partner()
            if not partner:
                continue
            vals = {}
            if partner.civil_status_id != patient.civil_status_id:
                vals["civil_status_id"] = patient.civil_status_id.id
            if partner.nationality_id != patient.nationality_id:
                vals["nationality_id"] = patient.nationality_id.id
            if vals:
                partner.with_context(mediflow_no_sync=True).write(vals)

    # ----- Residencia: dirección del contacto -----
    @api.depends("partner_id.street", "partner_id.street2", "partner_id.state_id",
                 "partner_id.city_id", "partner_id.l10n_ec_parish_id")
    def _compute_residence_address(self):
        for patient in self:
            partner = patient._get_sync_partner()
            patient.residence_street = partner.street
            patient.residence_street2 = partner.street2
            patient.residence_state_id = partner.state_id
            patient.residence_city_id = partner.city_id
            patient.residence_parish_id = partner.l10n_ec_parish_id

    def _inverse_residence_address(self):
        for patient in self:
            partner = patient._get_sync_partner()
            if not partner:
                continue
            new = {
                "street": patient.residence_street or False,
                "street2": patient.residence_street2 or False,
                "state_id": patient.residence_state_id.id,
                "city_id": patient.residence_city_id.id,
                "l10n_ec_parish_id": patient.residence_parish_id.id,
            }
            # Igual que en Contactos: el nombre del cantón va en «city» y el
            # país sale de la provincia.
            if patient.residence_city_id:
                new["city"] = patient.residence_city_id.name
            if patient.residence_state_id:
                new["country_id"] = patient.residence_state_id.country_id.id
            vals = {key: value for key, value in new.items()
                    if partner._fields[key].convert_to_write(partner[key], partner)
                    != value}
            if vals:
                partner.with_context(mediflow_no_sync=True).write(vals)

    # ----- Cascada provincia → cantón → parroquia -----
    @api.onchange("birth_state_id")
    def _onchange_birth_state_id(self):
        if self.birth_city_id.state_id != self.birth_state_id:
            self.birth_city_id = False

    @api.onchange("birth_city_id")
    def _onchange_birth_city_id(self):
        if self.birth_city_id:
            self.birth_state_id = self.birth_city_id.state_id
        if self.birth_parish_id.city_id != self.birth_city_id:
            self.birth_parish_id = False

    @api.onchange("residence_state_id")
    def _onchange_residence_state_id(self):
        if self.residence_city_id.state_id != self.residence_state_id:
            self.residence_city_id = False

    @api.onchange("residence_city_id")
    def _onchange_residence_city_id(self):
        if self.residence_city_id:
            self.residence_state_id = self.residence_city_id.state_id
        if self.residence_parish_id.city_id != self.residence_city_id:
            self.residence_parish_id = False

    def _push_gender_birthdate_to_partner(self, only_empty=False):
        """Copia género y fecha de nacimiento de la ficha al contacto.

        Mismo criterio que mediflow: un valor vacío en la ficha no borra el
        del contacto, y con only_empty=True solo se rellena lo vacío.
        """
        for patient in self:
            partner = patient._get_sync_partner()
            if not partner:
                continue
            vals = {}
            gender = patient.gender if patient.gender != "unknown" else False
            if gender and gender != partner.gender \
                    and not (only_empty and partner.gender):
                vals["gender"] = gender
            if patient.birthdate and patient.birthdate != partner.birthdate_date \
                    and not (only_empty and partner.birthdate_date):
                vals["birthdate_date"] = patient.birthdate
            if vals:
                partner.with_context(mediflow_no_sync=True).write(vals)

    def _pull_gender_birthdate_from_partner(self):
        """Rellena en la ficha el género y la fecha de nacimiento vacíos."""
        for patient in self.sudo():
            partner = patient._get_sync_partner()
            if not partner or patient.state in patient._sm_terminal:
                continue
            vals = {}
            if patient.gender in (False, "unknown") and partner.gender:
                vals["gender"] = partner.gender
            if not patient.birthdate and partner.birthdate_date:
                vals["birthdate"] = partner.birthdate_date
            if vals:
                patient.with_context(mediflow_no_sync=True).write(vals)

    def _link_personal_data_with_partner(self):
        """Al vincular ficha y contacto, cada lado completa lo que tenga vacío."""
        self._pull_gender_birthdate_from_partner()
        self._push_gender_birthdate_to_partner(only_empty=True)

    @api.model
    def _align_personal_data_with_partners(self):
        """Alinea las fichas existentes con sus contactos al instalar o
        actualizar el módulo. Solo se rellenan los vacíos; si ficha y contacto
        tienen valores distintos, no se cambia nada y queda en el log.
        """
        patients = self.sudo().with_context(active_test=False).search([])
        patients._link_personal_data_with_partner()
        for patient in patients:
            partner = patient._get_sync_partner()
            if not partner:
                continue
            gender = patient.gender if patient.gender != "unknown" else False
            if gender and partner.gender and gender != partner.gender:
                _logger.warning(
                    "Ficha %s (id %s): el género (%s) no coincide con el del "
                    "contacto %s (%s). No se cambió ninguno.",
                    patient.mrn, patient.id, gender, partner.id, partner.gender)
            if patient.birthdate and partner.birthdate_date \
                    and patient.birthdate != partner.birthdate_date:
                _logger.warning(
                    "Ficha %s (id %s): la fecha de nacimiento (%s) no coincide "
                    "con la del contacto %s (%s). No se cambió ninguna.",
                    patient.mrn, patient.id, patient.birthdate, partner.id,
                    partner.birthdate_date)

    @api.model_create_multi
    def create(self, vals_list):
        vals_list = [dict(vals) for vals in vals_list]
        emergency_commands = [
            vals.pop("emergency_contact_ids", None) for vals in vals_list]
        patients = super().create(vals_list)
        for patient, commands in zip(patients, emergency_commands):
            if commands:
                patient._write_emergency_contacts(commands)
        # Igual que mediflow al crear: solo se completa lo vacío del contacto.
        patients._push_occupation_to_partner(only_empty=True)
        patients._link_personal_data_with_partner()
        return patients

    def write(self, vals):
        vals = dict(vals)
        commands = vals.pop("emergency_contact_ids", None)
        res = super().write(vals) if vals or commands is None else True
        if commands:
            for patient in self:
                patient._write_emergency_contacts(commands)
        if self.env.context.get("mediflow_no_sync"):
            return res
        if vals.get("partner_id"):
            # Al cambiar de contacto solo se rellena lo que tenga vacío.
            self._push_occupation_to_partner(only_empty=True)
            self._link_personal_data_with_partner()
            return res
        if "occupation" in vals:
            self._push_occupation_to_partner()
        if "gender" in vals or "birthdate" in vals:
            self._push_gender_birthdate_to_partner()
        return res
