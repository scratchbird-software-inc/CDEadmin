"""Firebird administration: the shared relational behaviour plus the attachment kind."""

from pgadmin.cdeadmin.sdk.relational import RelationalClientError
from . import attachments
from ..relational_admin import RelationalAdministration


class FirebirdAdministration(RelationalAdministration):
    def catalog(self, catalog):
        value = super().catalog(catalog)
        for resource in value.get('objects', []):
            if resource['resource_kind'] != 'attachment':
                continue
            inspect = next((item for item in resource.get('operations', []) if item['operation_id'] == 'inspect'), None)
            resource['operations'] = [inspect or {
                'operation_id': 'inspect', 'title': 'Inspect', 'mutation_class': 'read',
                'target_required': True, 'confirmation_required': False, 'form': self._form('attachment', 'inspect')}] + [{
                'operation_id': operation, 'title': attachments.form(operation, self._field)['title'],
                'mutation_class': 'destructive', 'target_required': True,
                'confirmation_required': True, 'form': attachments.form(operation, self._field)}
                for operation in sorted(attachments.OPERATIONS - {'inspect'})]
        return value

    def _form(self, kind, operation):
        if kind == 'attachment' and operation in attachments.OPERATIONS - {'inspect'}:
            return attachments.form(operation, self._field)
        return super()._form(kind, operation)

    def validate(self, request):
        if request.get('resource_kind') == 'attachment' and request.get('operation_id') != 'inspect':
            try:
                attachments.compile_operation(request['operation_id'], request.get('draft', {}),
                                              request.get('target_resource'))
            except RelationalClientError as error:
                return {'errors': [{'field_id': None, 'code': 'invalid_attachment', 'message': str(error)}]}
            return {'errors': []}
        return super().validate(request)

    def _compile(self, request):
        if request.get('resource_kind') == 'attachment':
            statements = attachments.compile_operation(
                request['operation_id'], request.get('draft', {}), request.get('target_resource'))
            return {'statements': [{'source': sql, 'parameters': parameters} for sql, parameters in statements]}
        return super()._compile(request)
