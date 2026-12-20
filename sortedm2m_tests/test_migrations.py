from django.db import migrations, models
from django.db.migrations.optimizer import MigrationOptimizer

from sortedm2m.fields import SortedManyToManyField
from sortedm2m.operations import AlterSortedManyToManyField, RenameSortedManyToManyField

from .test_base import OperationTestBase


class OperationTests(OperationTestBase):

    available_apps = ["example.testapp"]
    databases = {'default'}

    def test_squashing_preserves_sorted_renames(self):
        operations = [
            RenameSortedManyToManyField("Pony", "stables", "barns"),
            RenameSortedManyToManyField("Pony", "barns", "sheds"),
        ]
        optimized = MigrationOptimizer().optimize(operations, "test_rename")
        self.assertTrue(all(isinstance(op, RenameSortedManyToManyField) for op in optimized))
        self.assertEqual(optimized[0].old_name, "stables")
        self.assertEqual(optimized[-1].new_name, "sheds")

    def test_rename_sorted_field_preserves_order(self):
        app = "test_rename"
        state = self.set_up_test_model(app, second_model=True)
        state = self.apply_operations(app, state, [
            migrations.AddField("Pony", "stables", SortedManyToManyField("Stable")),
        ])
        Pony = state.apps.get_model(app, "Pony")
        Stable = state.apps.get_model(app, "Stable")
        pony = Pony.objects.create(weight=10)
        first = Stable.objects.create()
        second = Stable.objects.create()
        through = Pony.stables.through
        through.objects.create(pony=pony, stable=first, sort_value=7)
        through.objects.create(pony=pony, stable=second, sort_value=3)
        expected = [(second.pk, 3), (first.pk, 7)]

        rename = RenameSortedManyToManyField("Pony", "stables", "barns")
        renamed = self.apply_operations(app, state.clone(), [rename])
        through = renamed.apps.get_model(app, "Pony").barns.through
        self.assertEqual(list(through.objects.values_list("stable_id", "sort_value")), expected)

        self.unapply_operations(app, state, [rename])
        self.assertEqual(list(Pony.stables.through.objects.values_list("stable_id", "sort_value")), expected)

    def test_alter_field_m2m(self):
        project_state = self.set_up_test_model("test_alflmm", second_model=True)

        project_state = self.apply_operations(
            "test_alflmm",
            project_state,
            operations=[
                migrations.AddField(
                    "Pony",
                    "stables",
                    models.ManyToManyField("Stable", related_name="ponies"),
                )
            ],
        )
        Pony = project_state.apps.get_model("test_alflmm", "Pony")
        self.assertFalse(Pony._meta.get_field("stables").blank)

        with self.assertRaises(TypeError):
            self.apply_operations(
                "test_alflmm",
                project_state,
                operations=[
                    AlterSortedManyToManyField(
                        "Pony",
                        "stables",
                        models.ManyToManyField(
                            to="Stable", related_name="ponies", blank=True
                        ),
                    )
                ],
            )

    def test_alter_field_m2m_to_sorted(self):
        project_state = self.set_up_test_model("test_alflmm", second_model=True)

        project_state = self.apply_operations(
            "test_alflmm",
            project_state,
            operations=[
                migrations.AddField(
                    "Pony",
                    "stables",
                    models.ManyToManyField("Stable", related_name="ponies"),
                )
            ],
        )
        Pony = project_state.apps.get_model("test_alflmm", "Pony")
        self.assertIsInstance(Pony._meta.get_field("stables"), models.ManyToManyField)

        project_state = self.apply_operations(
            "test_alflmm",
            project_state,
            operations=[
                AlterSortedManyToManyField(
                    "Pony",
                    "stables",
                    SortedManyToManyField(
                        to="Stable", related_name="ponies", blank=True
                    ),
                )
            ],
        )
        Pony = project_state.apps.get_model("test_alflmm", "Pony")
        self.assertIsInstance(Pony._meta.get_field("stables"), SortedManyToManyField)

    def test_alter_field_sortedm2m_to_m2m(self):
        project_state = self.set_up_test_model("test_alflmm", second_model=True)

        project_state = self.apply_operations(
            "test_alflmm",
            project_state,
            operations=[
                migrations.AddField(
                    "Pony",
                    "stables",
                    SortedManyToManyField("Stable", related_name="ponies"),
                )
            ],
        )
        Pony = project_state.apps.get_model("test_alflmm", "Pony")
        self.assertIsInstance(Pony._meta.get_field("stables"), SortedManyToManyField)

        project_state = self.apply_operations(
            "test_alflmm",
            project_state,
            operations=[
                AlterSortedManyToManyField(
                    "Pony",
                    "stables",
                    models.ManyToManyField(
                        to="Stable", related_name="ponies", blank=True
                    ),
                )
            ],
        )
        Pony = project_state.apps.get_model("test_alflmm", "Pony")
        self.assertIsInstance(Pony._meta.get_field("stables"), models.ManyToManyField)

    def test_unapply_alter_field_m2m_to_sortedm2m(self):
        project_state = self.set_up_test_model("test_alflmm", second_model=True)

        project_state = self.apply_operations(
            "test_alflmm",
            project_state,
            operations=[
                migrations.AddField(
                    "Pony",
                    "stables",
                    models.ManyToManyField("Stable", related_name="ponies"),
                )
            ],
        )
        Pony = project_state.apps.get_model("test_alflmm", "Pony")
        self.assertIsInstance(Pony._meta.get_field("stables"), models.ManyToManyField)

        new_state = project_state.clone()

        new_state = self.apply_operations(
            "test_alflmm",
            new_state,
            operations=[
                AlterSortedManyToManyField(
                    "Pony",
                    "stables",
                    SortedManyToManyField(
                        to="Stable", related_name="ponies", blank=True
                    ),
                )
            ],
        )
        Pony = new_state.apps.get_model("test_alflmm", "Pony")
        self.assertIsInstance(Pony._meta.get_field("stables"), SortedManyToManyField)

        original_state = self.unapply_operations(
            "test_alflmm",
            project_state,
            operations=[
                AlterSortedManyToManyField(
                    "Pony",
                    "stables",
                    SortedManyToManyField(
                        to="Stable", related_name="ponies", blank=True
                    ),
                )
            ],
        )
        Pony = original_state.apps.get_model("test_alflmm", "Pony")
        self.assertIsInstance(Pony._meta.get_field("stables"), models.ManyToManyField)

    def test_unapply_alter_field_sortedm2m_to_m2m(self):
        project_state = self.set_up_test_model("test_alflmm", second_model=True)

        project_state = self.apply_operations(
            "test_alflmm",
            project_state,
            operations=[
                migrations.AddField(
                    "Pony",
                    "stables",
                    SortedManyToManyField("Stable", related_name="ponies"),
                )
            ],
        )
        Pony = project_state.apps.get_model("test_alflmm", "Pony")
        self.assertIsInstance(Pony._meta.get_field("stables"), SortedManyToManyField)

        new_state = project_state.clone()

        new_state = self.apply_operations(
            "test_alflmm",
            new_state,
            operations=[
                AlterSortedManyToManyField(
                    "Pony",
                    "stables",
                    models.ManyToManyField(
                        to="Stable", related_name="ponies", blank=True
                    ),
                )
            ],
        )
        Pony = new_state.apps.get_model("test_alflmm", "Pony")
        self.assertIsInstance(Pony._meta.get_field("stables"), models.ManyToManyField)

        original_state = self.unapply_operations(
            "test_alflmm",
            project_state,
            operations=[
                AlterSortedManyToManyField(
                    "Pony",
                    "stables",
                    models.ManyToManyField(
                        to="Stable", related_name="ponies", blank=True
                    ),
                )
            ],
        )
        Pony = original_state.apps.get_model("test_alflmm", "Pony")
        self.assertIsInstance(Pony._meta.get_field("stables"), SortedManyToManyField)
