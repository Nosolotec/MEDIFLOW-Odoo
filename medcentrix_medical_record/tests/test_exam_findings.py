from odoo.tests import Form, TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestExamFindings(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.nurse = new_test_user(
            cls.env, login="ef_nurse", groups="mediflow.group_mediflow_nurse")
        cls.reception = new_test_user(
            cls.env, login="ef_reception",
            groups="mediflow.group_mediflow_reception")
        cls.patient = cls.env["mediflow.patient"].create({
            "first_name": "Ana",
            "last_name": "Peralta",
            "id_type": "passport",
            "national_id": "P-EF-001",
        })

    def _create_encounter(self, user=None):
        Encounter = self.env["mediflow.encounter"]
        if user:
            Encounter = Encounter.with_user(user)
        return Encounter.create({"patient_id": self.patient.id})

    def test_items_preloaded_in_order(self):
        encounter = self._create_encounter()
        self.assertEqual(len(encounter.ros_finding_ids), 10)
        self.assertEqual(len(encounter.physical_finding_ids), 6)
        self.assertEqual(
            encounter.ros_finding_ids.sorted("sequence")[0].item_id,
            self.env.ref("medcentrix_medical_record.exam_item_ros_sense_organs"))
        self.assertEqual(
            encounter.physical_finding_ids.sorted("sequence")[-1].item_id,
            self.env.ref("medcentrix_medical_record.exam_item_physical_limbs"))
        # Sin marcar equivale a N/A
        self.assertFalse(any(encounter.ros_finding_ids.mapped("result")))

    def test_reception_creates_encounter(self):
        # Recepción no tiene acceso a los hallazgos, pero la cita se crea
        encounter = self._create_encounter(self.reception)
        self.assertEqual(len(encounter.sudo().ros_finding_ids), 10)

    def test_description_only_with_pathology(self):
        encounter = self._create_encounter()
        finding = encounter.ros_finding_ids[0].with_user(self.nurse)
        finding.write({"result": "with_pathology", "description": "Otitis media"})
        self.assertEqual(finding.description, "Otitis media")
        finding.write({"result": "without_pathology"})
        self.assertFalse(finding.description)
        finding.write({"result": False, "description": "No aplica"})
        self.assertFalse(finding.description)

    def test_form_clears_description(self):
        encounter = self._create_encounter()
        with Form(encounter.with_user(self.nurse)) as form:
            with form.ros_finding_ids.edit(0) as line:
                line.result = "with_pathology"
                line.description = "Rinitis"
                line.result = "without_pathology"
                self.assertFalse(line.description)

    def test_load_items_adds_missing(self):
        encounter = self._create_encounter()
        encounter.ros_finding_ids[0].unlink()
        new_item = self.env["mediflow.exam.item"].create(
            {"name": "Piel y faneras", "section": "ros", "sequence": 11})
        encounter.with_user(self.nurse).action_load_exam_items()
        self.assertEqual(len(encounter.ros_finding_ids), 11)
        self.assertIn(new_item, encounter.ros_finding_ids.item_id)
        # Volver a cargar no duplica
        encounter.with_user(self.nurse).action_load_exam_items()
        self.assertEqual(len(encounter.ros_finding_ids), 11)

    def test_inactive_items_not_loaded(self):
        self.env.ref("medcentrix_medical_record.exam_item_physical_pelvis").active = False
        encounter = self._create_encounter()
        self.assertEqual(len(encounter.physical_finding_ids), 5)

    def test_encounter_form_pages_order(self):
        arch = self.env["mediflow.encounter"].with_user(self.nurse).get_views(
            [(False, "form")])["views"]["form"]["arch"]
        ros = arch.index('name="review_of_systems"')
        vitals = arch.index('name="vitals"')
        physical = arch.index('name="regional_physical_exam"')
        assessment = arch.index('name="assessment"')
        self.assertLess(ros, vitals)
        self.assertLess(vitals, physical)
        self.assertLess(physical, assessment)
        arch = self.env["mediflow.encounter"].with_user(self.reception).get_views(
            [(False, "form")])["views"]["form"]["arch"]
        self.assertNotIn('name="review_of_systems"', arch)
