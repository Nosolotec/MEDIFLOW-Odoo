from odoo.tests import TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestEncounterFields(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.doctor = new_test_user(
            cls.env, login="enc_doctor", groups="mediflow.group_mediflow_doctor")
        cls.patient = cls.env["mediflow.patient"].create({
            "first_name": "Ana",
            "last_name": "Peralta",
            "id_type": "passport",
            "national_id": "P-ENC-001",
        })

    def _encounter_list(self, field_name):
        arch = self.env["mediflow.encounter"].with_user(self.doctor).get_views(
            [(False, "form")])["views"]["form"]["arch"]
        start = arch.index('name="%s"' % field_name)
        return arch[start:arch.index("</list>", start)]

    def test_respiratory_rate_after_pulse(self):
        columns = self._encounter_list("vital_ids")
        self.assertIn('name="respiratory_rate"', columns)
        self.assertLess(columns.index('name="pulse"'),
                        columns.index('name="respiratory_rate"'))
        self.assertLess(columns.index('name="respiratory_rate"'),
                        columns.index('name="systolic"'))

    def test_diagnosis_type_is_last_column(self):
        columns = self._encounter_list("problem_ids")
        self.assertGreater(columns.index('name="diagnosis_type"'),
                           columns.index('name="severity"'))
        self.assertNotIn("<field", columns[columns.index('name="diagnosis_type"'):])

    def test_doctor_sets_diagnosis_type(self):
        problem = self.env["mediflow.problem"].with_user(self.doctor).create({
            "name": "Faringitis",
            "patient_id": self.patient.id,
            "diagnosis_type": "presumptive",
        })
        self.assertEqual(problem.diagnosis_type, "presumptive")
        problem.diagnosis_type = "definitive"
        self.assertEqual(problem.diagnosis_type, "definitive")
        # Es opcional
        problem.diagnosis_type = False
        self.assertFalse(problem.diagnosis_type)
