from datetime import date

from odoo.tests import TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestPartnerSync(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Patient = cls.env["mediflow.patient"]
        cls.nurse = new_test_user(
            cls.env, login="sync_nurse", groups="mediflow.group_mediflow_nurse")
        cls.single = cls.env["res.partner.civil.status"].create({"name": "Soltero/a"})
        cls.married = cls.env["res.partner.civil.status"].create({"name": "Casado/a"})
        cls.ecuador = cls.env.ref("base.ec")
        cls.peru = cls.env.ref("base.pe")

    def _create_patient(self, **vals):
        defaults = {
            "first_name": "Ana",
            "last_name": "Peralta",
            "id_type": "passport",
            "national_id": "P-SYNC-%s" % len(self.Patient.search([])),
        }
        defaults.update(vals)
        return self.Patient.create(defaults)

    # ----- Estado civil y nacionalidad: un solo valor, el del contacto -----
    def test_civil_status_and_nationality_from_patient(self):
        patient = self._create_patient(
            civil_status_id=self.single.id, nationality_id=self.ecuador.id)
        self.assertEqual(patient.partner_id.civil_status_id, self.single)
        self.assertEqual(patient.partner_id.nationality_id, self.ecuador)
        patient.civil_status_id = self.married
        self.assertEqual(patient.partner_id.civil_status_id, self.married)

    def test_civil_status_and_nationality_from_contact(self):
        patient = self._create_patient()
        patient.partner_id.write(
            {"civil_status_id": self.married.id, "nationality_id": self.peru.id})
        self.assertEqual(patient.civil_status_id, self.married)
        self.assertEqual(patient.nationality_id, self.peru)

    def test_nurse_sets_civil_status_without_contact_rights(self):
        patient = self._create_patient()
        patient.with_user(self.nurse).write({
            "civil_status_id": self.single.id,
            "gender": "female",
            "birthdate": date(1990, 5, 4),
        })
        partner = patient.partner_id
        self.assertEqual(partner.civil_status_id, self.single)
        self.assertEqual(partner.gender, "female")
        self.assertEqual(partner.birthdate_date, date(1990, 5, 4))

    # ----- Género y fecha de nacimiento: se copian en los dos sentidos -----
    def test_gender_birthdate_from_patient(self):
        patient = self._create_patient(gender="female", birthdate=date(1990, 5, 4))
        self.assertEqual(patient.partner_id.gender, "female")
        self.assertEqual(patient.partner_id.birthdate_date, date(1990, 5, 4))
        patient.write({"gender": "male", "birthdate": date(1991, 1, 2)})
        self.assertEqual(patient.partner_id.gender, "male")
        self.assertEqual(patient.partner_id.birthdate_date, date(1991, 1, 2))

    def test_gender_birthdate_from_contact(self):
        patient = self._create_patient()
        patient.partner_id.write({"gender": "female", "birthdate_date": date(1985, 3, 9)})
        self.assertEqual(patient.gender, "female")
        self.assertEqual(patient.birthdate, date(1985, 3, 9))

    def test_unknown_gender_does_not_clear_contact(self):
        patient = self._create_patient(gender="female")
        patient.gender = "unknown"
        self.assertEqual(patient.partner_id.gender, "female")

    def test_empty_contact_value_does_not_clear_patient(self):
        patient = self._create_patient(birthdate=date(1990, 5, 4))
        patient.partner_id.birthdate_date = False
        self.assertEqual(patient.birthdate, date(1990, 5, 4))

    def test_link_existing_contact_fills_only_empty(self):
        partner = self.env["res.partner"].create({
            "name": "Peralta Ana",
            "gender": "female",
            "birthdate_date": date(1980, 1, 1),
        })
        # La ficha no trae género: se toma del contacto.
        # La ficha trae otra fecha: el contacto conserva la suya.
        patient = self._create_patient(
            partner_id=partner.id, birthdate=date(1981, 2, 2))
        self.assertEqual(patient.gender, "female")
        self.assertEqual(patient.birthdate, date(1981, 2, 2))
        self.assertEqual(partner.birthdate_date, date(1980, 1, 1))

    def test_align_existing_data_keeps_conflicts(self):
        patient = self._create_patient(gender="male", birthdate=date(2000, 12, 15))
        partner = patient.partner_id
        # Datos previos a la instalación del módulo, sin sincronizar
        partner.with_context(mediflow_no_sync=True).write(
            {"gender": False, "birthdate_date": date(2000, 12, 22)})
        with self.assertLogs(
                "odoo.addons.medcentrix_medical_record.models.mediflow_patient",
                level="WARNING") as logs:
            self.Patient._align_personal_data_with_partners()
        self.assertEqual(partner.gender, "male")
        self.assertEqual(partner.birthdate_date, date(2000, 12, 22))
        self.assertEqual(patient.birthdate, date(2000, 12, 15))
        self.assertIn(patient.mrn, logs.output[0])

    def test_terminal_patient_is_not_modified(self):
        patient = self._create_patient(birthdate=date(1950, 1, 1))
        patient.action_activate()
        patient.transition("deceased")
        patient.partner_id.birthdate_date = date(1951, 1, 1)
        self.assertEqual(patient.birthdate, date(1950, 1, 1))
