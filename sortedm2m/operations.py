from django.db import models
from django.db.migrations.operations import AlterField, RenameField

from .compat import get_apps_from_state, get_field, get_rel


class AlterSortedManyToManyField(AlterField):
    """A migration operation to transform a ManyToManyField into a
    SortedManyToManyField and vice versa."""

    def database_forwards(self, app_label, schema_editor, from_state, to_state):
        to_apps = get_apps_from_state(to_state)
        to_model = to_apps.get_model(app_label, self.model_name)
        if self.allow_migrate_model(schema_editor.connection.alias, to_model):
            to_field = get_field(to_model, self.name)

            from_apps = get_apps_from_state(from_state)
            from_model = from_apps.get_model(app_label, self.model_name)
            from_field = get_field(from_model, self.name)

            to_m2m_model = get_rel(to_field).through
            from_m2m_model = get_rel(from_field).through

            # M2M -> SortedM2M
            if getattr(to_field, 'sorted', False):
                self.add_sort_value_field(schema_editor, to_m2m_model)
            # SortedM2M -> M2M
            elif getattr(from_field, 'sorted', False):
                self.remove_sort_value_field(schema_editor, from_m2m_model)
            else:
                raise TypeError(
                    '{operation} should only be used when changing a '
                    'SortedManyToManyField into a ManyToManyField or a '
                    'ManyToManyField into a SortedManyToManyField.'
                    .format(operation=self.__class__.__name__))

    def database_backwards(self, app_label, schema_editor, from_state, to_state):
        from_apps = get_apps_from_state(from_state)
        from_model = from_apps.get_model(app_label, self.model_name)
        from_field = get_field(from_model, self.name)

        to_apps = get_apps_from_state(to_state)
        to_model = to_apps.get_model(app_label, self.model_name)

        if self.allow_migrate_model(schema_editor.connection.alias, to_model):
            to_field = get_field(to_model, self.name)
            from_m2m_model = get_rel(from_field).through
            to_m2m_model = get_rel(to_field).through

            # The `to_state` is the OLDER state.

            # M2M -> SortedM2M (backwards)
            if getattr(to_field, 'sorted', False):
                self.add_sort_value_field(schema_editor, to_m2m_model)
            # SortedM2M -> M2M (backwards)
            elif getattr(from_field, 'sorted', False):
                self.remove_sort_value_field(schema_editor, from_m2m_model)
            else:
                raise TypeError(
                    '{operation} should only be used when changing a '
                    'SortedManyToManyField into a ManyToManyField or a '
                    'ManyToManyField into a SortedManyToManyField.'
                    .format(operation=self.__class__.__name__))

    def add_sort_value_field(self, schema_editor, model):
        field = self.make_sort_by_field(model)
        schema_editor.add_field(model, field)

    @staticmethod
    def remove_sort_value_field(schema_editor, model):
        field = get_field(model, model._sort_field_name)  # pylint: disable=protected-access
        schema_editor.remove_field(model, field)

    @staticmethod
    def make_sort_by_field(model):
        field_name = model._sort_field_name  # pylint: disable=protected-access
        field = models.IntegerField(name=field_name, default=0)
        field.set_attributes_from_name(field_name)
        return field


class RenameSortedManyToManyField(RenameField):
    """Rename the intermediate table without rebuilding its ordered rows."""

    def reduce(self, operation, app_label):
        # Django would squash consecutive renames into a plain RenameField.
        if isinstance(operation, RenameField):
            return False
        return super().reduce(operation, app_label)

    def database_forwards(self, app_label, schema_editor, from_state, to_state):
        self._rename_table(app_label, schema_editor, from_state, to_state, self.old_name, self.new_name)

    def database_backwards(self, app_label, schema_editor, from_state, to_state):
        self._rename_table(app_label, schema_editor, from_state, to_state, self.new_name, self.old_name)

    def _rename_table(self, app_label, schema_editor, from_state, to_state, old_name, new_name):
        to_model = to_state.apps.get_model(app_label, self.model_name)
        if not self.allow_migrate_model(schema_editor.connection.alias, to_model):
            return

        from_model = from_state.apps.get_model(app_label, self.model_name)
        old_field = get_field(from_model, old_name)
        new_field = get_field(to_model, new_name)
        if not getattr(old_field, 'sorted', False):
            raise TypeError('RenameSortedManyToManyField requires a sorted many-to-many field.')

        # SQLite's normal RenameField copies only the primary and foreign keys,
        # omitting the sort column. A pure rename leaves all columns intact.
        schema_editor.alter_db_table(get_rel(old_field).through, old_field.m2m_db_table(), new_field.m2m_db_table())
