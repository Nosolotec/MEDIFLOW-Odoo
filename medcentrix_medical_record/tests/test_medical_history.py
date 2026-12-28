from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestMedicalHistory(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.nurse = new_test_user(
            cls.env, login="mh_nurse", groups="mediflow.group_mediflow_nurse")
        cls.reception = new_test_user(
            cls.env, login="mh_reception",
            groups="mediflow.group_mediflow_reception")
        cls.patient = cls.env["mediflow.patient"].create({
            "first_name": "Ana",
            "last_name": "Peralta",
            "id_type": "passport",
            "national_id": "P-MH-001",
        })
        cls.Disease = cls.env["mediflow.family.disease"]

    def test_catalog_has_requirement_diseases(self):
        self.assertEqual(self.Disease.search_count([
            ("id", "in", [
                self.env.ref("medcentrix_medical_record.family_disease_%s" % name).id
                for name in ("heart_disease", "diabetes", "cerebrovascular_disease",
                             "hypertension", "cancer", "tuberculosis",
                             "mental_illness", "infectious_disease", "malformation")
            ])]), 9)

    def test_nurse_records_history(self):
        diabetes = self.env.ref("medcentrix_medical_record.family_disease_diabetes")
        cancer = self.env.ref("medcentrix_medical_record.family_disease_cancer")
        self.patient.with_user(self.nurse).write({
            "personal_history": "Apendicectomía 2010.\nAsma en la infancia.",
            "family_disease_ids": [(6, 0, (diabetes | cancer).ids)],
        })
        self.assertEqual(self.patient.family_disease_ids, diabetes | cancer)
        self.assertIn("Asma", self.patient.personal_history)

    def test_nurse_adds_new_disease_to_catalog(self):
        # Sin opción «Otro»: la enfermedad nueva se crea desde la ficha
        disease = self.Disease.with_user(self.nurse).create({"name": "Lupus"})
        self.patient.with_user(self.nurse).write(
            {"family_disease_ids": [(4, disease.id)]})
        self.assertIn(disease, self.patient.family_disease_ids)
        with self.assertRaises(AccessError):
            disease.with_user(self.nurse).write({"name": "Lupus eritematoso"})

    def test_reception_has_no_access_to_history(self):
        with self.assertRaises(AccessError):
            self.patient.with_user(self.reception).read(["personal_history"])
