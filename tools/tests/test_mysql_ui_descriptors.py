"""MySQL UI bindings must reach the real native plan compiler."""
import json
from pathlib import Path
import re

import test_cdeadmin_relational_providers  # noqa: F401
from pgadmin.cdeadmin.providers.mysql_family.provider import MYSQL_ADMINISTRATION,MYSQL_PROFILE
from pgadmin.cdeadmin.providers.mysql_family import mysql_table_options
from pgadmin.cdeadmin.visual_admin import catalog_for_engine

FOLDER=Path(__file__).resolve().parents[2]/'web/pgadmin/cdeadmin/ui_descriptors/mysql'


def load(name):return json.loads((FOLDER/name).read_text())


def test_capabilities_match_current_admin_catalog_including_read_only_and_post_beta_scope():
    actual=MYSQL_ADMINISTRATION.catalog(catalog_for_engine('mysql'))
    expected={row['resource_kind']:{op['operation_id'] for op in row['operations']} for row in actual['objects']}
    for kind in MYSQL_PROFILE.resource_kinds:expected.setdefault(kind,set())
    expected['server-status']={'inspect'}  # DM-ADM-03: a read-only status block; the catalog fixture predates it
    declared={row['resource_kind']:{op['operation_id'] for op in row['operations']} for row in load('capabilities.json')['kinds']}
    assert declared==expected
    column=next(row for row in load('capabilities.json')['kinds'] if row['resource_kind']=='column')
    # Owner ruling 2026-12-13: the two masking operations are in progress, not post-beta.
    assert all(op['support_state']=='experimental' for op in column['operations'] if 'masking_policy' in op['operation_id'])


def test_every_stored_routine_field_binding_reaches_its_native_create_or_alter_path():
    # One routine form serves procedures, functions and scheduled events (merged 2026-11-05:
    # the descriptor service serves one form per family). A variant's fields are its visible_when.
    form=load('forms/routine.form.json')
    assert form['status']=='complete' and form['resource_kinds']==['procedure','function','event']
    def shown(field,variant):
        rule=field.get('visible_when')
        return not rule or (variant==rule['equals'] if 'equals' in rule else variant in rule['in'])
    target={'display_path':['db','owned'],'display_name':'owned'}
    for kind,variant in [('procedure','procedure'),('function','function'),('event','scheduled')]:
        for mode in ('create','alter'):
            if kind=='event':
                base=({'name':'owned','database':'db','body':'SET @a=1','schedule':'EVERY 1 HOUR'} if mode=='create'
                      else {'comment':'base'})
                base.update(definer_user='owner',definer_host='localhost')  # MySQL takes user and host together
            else:
                base=({'name':'owned','database':'db','body':'BEGIN SELECT 1; END' if kind=='procedure' else 'RETURN 1',
                       'definer_user':'owner','definer_host':'localhost',**({'returns':'INT'} if kind=='function' else {})}
                      if mode=='create' else {})
            def compiled(draft):
                request={'resource_kind':kind,'operation_id':mode,'draft':draft,'target_resource':target}
                assert not MYSQL_ADMINISTRATION.validate(request)['errors'],(kind,mode,draft)
                return MYSQL_ADMINISTRATION._compile(request)['statements']
            samples={'name':'changed','parent':'changed_db','database':'changed_db',
                'body':'BEGIN SELECT 2; END' if kind=='procedure' else 'RETURN 2',
                'comment':'changed','event_comment':'changed','clear_comment':True,'returns':'BIGINT','if_not_exists':True,
                'parameters':[{'name':'arg','type':'INT','mode':'IN'}],
                'security_create':'INVOKER','security_alter':'INVOKER','data_access_create':'NO SQL','data_access_alter':'NO SQL',
                'deterministic':True,'language':'SQL','definer_user':'changed_owner','definer_host':'changed_host',
                'event_definer_user':'changed_owner','event_definer_host':'changed_host',
                'body_create':'SET @a=2','body_alter':'SET @a=2','schedule_create':'EVERY 2 HOUR','schedule_alter':'EVERY 2 HOUR',
                'completion_create':'PRESERVE','completion_alter':'PRESERVE','status_create':'DISABLE','status_alter':'DISABLE',
                'time_zone':'+00:00'}
            for field in form['fields']:
                if (mode not in field.get('modes',['create','alter']) or field['field_id']=='confirmation' or field.get('ui_only')
                        or not shown(field,variant) or (mode=='alter' and field.get('editable_after_create') is False)):
                    continue
                draft=json.loads(json.dumps(base))
                if field['field_id']=='parent':draft.pop('database')
                if field['field_id']=='clear_comment':draft.pop('comment',None)
                bind(draft,field,samples[field['field_id']])
                actual=compiled(draft)
                if field['field_id']=='time_zone':  # set for the statement's session, not a clause
                    assert actual[0]=={'source':'SET SESSION time_zone=%s','parameters':('+00:00',)},actual
                elif mode=='create':assert actual!=compiled(base),(kind,field['field_id'])
                else:  # ALTER [DEFINER=...] <KIND>
                    assert actual[-1]['source'].startswith('ALTER ') and ' '+kind.upper()+' ' in actual[-1]['source'],(kind,field['field_id'])


def test_every_trigger_field_reaches_the_native_compiler_without_invented_flags():
    form=load('forms/trigger.form.json')
    base={'name':'owned','table':['db','t'],'body':'SET NEW.id=NEW.id','definer_user':'owner','definer_host':'localhost'}
    samples={'name':'changed','parent':'db','table':['db','other'],'timing':'AFTER','event':'UPDATE',
        'if_not_exists':True,'body':'BEGIN SET NEW.id=2; END','order':'FOLLOWS','other_trigger':'anchor',
        'definer_user':'changed_owner','definer_host':'changed_host'}
    def compiled(draft):
        request={'resource_kind':'trigger','operation_id':'create','draft':draft}
        assert not MYSQL_ADMINISTRATION.validate(request)['errors']
        return MYSQL_ADMINISTRATION._compile(request)['statements']
    for field in form['fields']:
        draft=json.loads(json.dumps(base));name=field['field_id']
        if name=='order':draft['other_trigger']='anchor'
        if name=='other_trigger':draft['order']='FOLLOWS'
        bind(draft,field,samples[name]);result=compiled(draft)
        if name=='parent':assert result==compiled(base)  # Confirms the table's native schema.
        else:assert result!=compiled(base),name
    assert not {'active','position','when','columns_of'} & {field['field_id'] for field in form['fields']}


def variant_fields(form,variant,mode):
    """The fields a family form shows for a variant and mode, as the editor does."""
    by_id={field['field_id']:field for field in form['fields']}
    def shown(field):  # a rule on another field holds only where that field is itself shown
        rule=field.get('visible_when')
        if not rule:return True
        if rule.get('field')=='variant':return variant==rule['equals'] if 'equals' in rule else variant in rule['in']
        return rule.get('field') not in by_id or shown(by_id[rule['field']])
    return [field for field in form['fields'] if mode in field.get('modes',['create','alter']) and not field.get('ui_only')
            and shown(field) and not (mode=='alter' and field.get('editable_after_create') is False)]


def bind(draft,field,value):
    path=field.get('backend_field_id',field['field_id'])
    match=re.fullmatch(r'constraints\[kind=(.+)\]',path)
    if match:
        for row in value:
            names={c['field_id']:c.get('backend_field_id',c['field_id']) for c in field['columns']}
            draft.setdefault('constraints',[]).append({'kind':match[1],**{names[k]:v for k,v in row.items()}})
    elif '.' in path:
        parent,key=path.split('.');draft.setdefault(parent,{})[key]=value
    elif field['control']=='grid' and field.get('item_kind')=='string':
        column=field['columns'][0]['field_id']  # the shell sends a string-list grid as plain strings
        draft[path]=[row[column] for row in value]
    elif field['control']=='grid':
        names={c['field_id']:c.get('backend_field_id',c['field_id']) for c in field['columns']}
        draft[path]=[{names[key]:item for key,item in row.items()} for row in value]
    else:draft[path]=value


def test_every_table_binding_changes_the_real_provider_plan_and_uses_accepted_native_values():
    form=load('forms/table.form.json')
    samples={'name':'changed_table','temporary':True,'parent':['changed_database'],'columns':[{'name':'changed_column','type':'BIGINT'}],
        'primary_key':[{'name':'pk','columns':['id']}], 'unique_constraints':[{'name':'uq','columns':['id']}],
        'foreign_keys':[{'name':'fk','columns':['id'],'references_table':['db','parent'],'references_columns':['id']}],
        'check_constraints':[{'name':'ck','expression':'id>0'}], 'engine':'InnoDB','character_set':'utf8mb4',
        'collation':'utf8mb4_bin','tablespace':'owned_space','row_format':'DYNAMIC','auto_increment':'9007199254740993',
        'compression':'ZLIB','encryption':'Y','secondary_engine':'owned_secondary',
        'engine_attribute':{'attribute':'literal'},'secondary_engine_attribute':{'attribute':'literal'},
        'comment':"quoted' 雪",'data_directory':'/owned/data','index_directory':'/owned/index','mysql_connection':'owned_server/remote'}
    base={'name':'owned','columns':[{'name':'id','type':'INT'}]}
    def planned(draft):
        request={'resource_kind':'table','operation_id':'create','draft':draft,'_provider_route':{'host':'owned','port':3306,'user':'operator'}}
        assert not MYSQL_ADMINISTRATION.validate(request)['errors']
        return MYSQL_ADMINISTRATION.plan(request)['provider_payload']['compiled']['statements']
    original=planned(base)
    for field in form['fields']:
        # Create-only: TEMPORARY, and the directories ALTER TABLE ignores (2026-11-05).
        assert field.get('modes',['create','alter'])==(['create'] if field['field_id'] in CREATE_ONLY_TABLE_FIELDS else ['create','alter'])
        name=field['field_id'];value=samples.get(name)
        if name not in samples:value=(field.get('options') or [{'value':'1'}])[0]['value']
        draft=json.loads(json.dumps(base));bind(draft,field,value)
        assert planned(draft)!=original,name
        path=field.get('backend_field_id',name)
        if path.startswith('mysql_table_options.'):
            assert path.split('.')[1] in mysql_table_options.KEYS
            if path.split('.')[1] in mysql_table_options.NUMBERS:assert isinstance(value,str),name
    columns=next(f for f in form['fields'] if f['field_id']=='columns')
    assert {c['field_id'] for c in columns['columns']}=={'name','type','nullable','default','unique','primary_key'}
    assert not form['omitted_tabs']  # Missing native controls are gaps, never absent engine concepts.
    assert form['status']=='complete' and form['gaps']


CREATE_ONLY_TABLE_FIELDS={'temporary','data_directory','index_directory'}


def test_every_table_option_binding_reaches_the_alter_compiler():
    # Reopened tables edit their options with ALTER TABLE; each option field binds there.
    form=load('forms/table.form.json')
    target={'resource_id':'table:db:t','resource_kind':'table','display_path':['db','t'],'display_name':'t'}
    samples={'engine':'InnoDB','character_set':'utf8mb4','collation':'utf8mb4_bin','tablespace':'owned_space',
        'auto_increment':'90','compression':'ZLIB','encryption':'Y','secondary_engine':'owned_secondary',
        'secondary_engine_attribute':{'attribute':'literal'},'comment':"quoted' 雪",'mysql_connection':'owned_server/remote'}
    def compiled(draft):
        request={'resource_kind':'table','operation_id':'alter','draft':draft,'target_resource':target}
        errors=MYSQL_ADMINISTRATION.validate(request)['errors']
        return errors,(None if errors else MYSQL_ADMINISTRATION._compile({**request,'draft':MYSQL_ADMINISTRATION._normalize_draft('table','alter',draft)})['statements'])
    bound=0
    for field in form['fields']:
        path=field.get('backend_field_id',field['field_id'])
        if field['field_id'] in CREATE_ONLY_TABLE_FIELDS or not (path.startswith('mysql_table_options.') or path=='mysql_connection'):continue
        value=samples.get(field['field_id'],(field.get('options') or [{'value':'1'}])[0]['value'])
        draft={};bind(draft,field,value)
        errors,statements=compiled(draft)
        assert not errors and len(statements)==1 and statements[0]['source'].startswith('ALTER TABLE `db`.`t` '),(field['field_id'],errors)
        bound+=1
    assert bound==24  # every table option field but the create-only directories
    for directory in ('data_directory','index_directory'):  # ALTER TABLE ignores them; refuse rather than drop
        errors,_=compiled({'mysql_table_options':{directory:'/owned'}})
        assert errors and 'created' in errors[0]['message'],directory
    # Options and the column diff together: the columns first, then one ALTER TABLE for the options.
    _errors,both=compiled({'add_columns':[{'name':'x','type':'INT'}],'mysql_table_options':{'comment':'c'}})
    assert [row['source'] for row in both]==['ALTER TABLE `db`.`t` ADD `x` INT','ALTER TABLE `db`.`t` COMMENT=%s']


def test_table_constraint_discriminators_and_foreign_identity_names_match_backend_contract():
    fields={f['field_id']:f for f in load('forms/table.form.json')['fields']}
    assert fields['primary_key']['backend_field_id']=='constraints[kind=PRIMARY KEY]'
    assert fields['unique_constraints']['backend_field_id']=='constraints[kind=UNIQUE]'
    assert fields['foreign_keys']['backend_field_id']=='constraints[kind=FOREIGN KEY]'
    assert fields['check_constraints']['backend_field_id']=='constraints[kind=CHECK]'
    children={c['field_id']:c for c in fields['foreign_keys']['columns']}
    assert {'references_table','references_columns'}<=children.keys()
    # The shell sends grid cells under their own field ids (it does not map a cell's
    # backend_field_id), so every cell is named as the compiler reads it.
    assert not [c['field_id'] for f in fields.values() for c in f.get('columns',[]) if 'backend_field_id' in c]


def test_every_view_binding_reaches_the_real_create_and_alter_compiler():
    form=load('forms/view.form.json')
    samples={'name':'changed_view','parent':'changed_database','query':'SELECT 2 AS changed',
        'column_aliases':[{'value':'changed_alias'}],
        'algorithm':'MERGE','check_option':'LOCAL','sql_security':'INVOKER',
        'definer_user':'changed_user','definer_host':'changed_host'}
    target={'display_path':['db','owned'],'display_name':'owned'}
    for mode in ('create','alter'):
        base={'definition':'SELECT 1 AS id','definer_user':'owner','definer_host':'localhost'}
        if mode=='create':base.update(name='owned',database='db')
        def compiled(draft):
            request={'resource_kind':'view','operation_id':mode,'draft':draft,'target_resource':target}
            assert not MYSQL_ADMINISTRATION.validate(request)['errors']
            return MYSQL_ADMINISTRATION._compile(request)['statements']
        original=compiled(base)
        for field in form['fields']:
            if mode not in field.get('modes',['create','alter']) or field.get('ui_only'):continue
            draft=dict(base);bind(draft,field,samples[field['field_id']])
            assert compiled(draft)!=original,(mode,field['field_id'])
    # Completed 2026-11-05 (live round trip); aliases are now offered.
    assert form['status']=='complete'
    assert not any(row['concept']=='Ordered output aliases' for row in form['gaps'])
    assert any(row['concept']=='Physical materialization' for row in form['gaps'])
    assert any(row['tab']=='Triggers' for row in form['omitted_tabs'])


def test_every_index_binding_reaches_its_native_create_or_rename_path():
    form=load('forms/index.form.json')
    samples={'name':'changed_index','table':['db','changed_table'],'index_kind':'FULLTEXT','unique':True,
        'columns':[{'name':'other','direction':'DESC','prefix_length':4}], 'comment':"quote' 雪",'method':'HASH',
        'visible':False,'algorithm':'INPLACE','lock':'NONE','key_block_size':'8','parser':'ngram',
        'engine_attribute':{'native':True},'secondary_engine_attribute':{'native':True}}
    base={'name':'owned','table':['db','t'],'columns':['word']}
    def compiled(draft):
        request={'resource_kind':'index','operation_id':'create','draft':draft}
        assert not MYSQL_ADMINISTRATION.validate(request)['errors']
        return MYSQL_ADMINISTRATION._compile(request)['statements']
    for field in form['fields']:
        if field['field_id']=='new_name':
            request={'resource_kind':'index','operation_id':'rename','draft':{'new_name':'changed'},
                'target_resource':{'display_name':'owned','display_path':['db','t','owned']}}
            assert 'TO `changed`' in MYSQL_ADMINISTRATION._compile(request)['statements'][0]['source']
            continue
        draft=dict(base)
        if field['field_id']=='parser':draft['index_kind']='FULLTEXT'
        original=compiled(draft)
        bind(draft,field,samples[field['field_id']])
        assert compiled(draft)!=original,field['field_id']
    # Completed 2026-11-05 (live round trip). Editing binds the index alter: visibility, then the name.
    assert form['status']=='complete' and not form['omitted_tabs']
    target={'display_name':'owned','display_path':['db','t','owned']}
    statements=MYSQL_ADMINISTRATION._compile({'resource_kind':'index','operation_id':'alter',
        'draft':{'new_name':'changed','visible':False},'target_resource':target})['statements']
    assert [row['source'] for row in statements]==['ALTER TABLE `db`.`t` ALTER INDEX `owned` INVISIBLE',
                                                   'ALTER TABLE `db`.`t` RENAME INDEX `owned` TO `changed`']
    visibility=next(op for op in load('operations.json')['operations'] if op['resource_kind']=='index' and op['operation_id']=='visibility')
    assert visibility['menu']['category']=='maintenance'


def test_every_user_and_role_binding_reaches_the_native_account_compiler():
    target={'display_name':'owned@localhost','native':{'user':'owned','host':'localhost'}}
    samples={'name':'changed','host':'127.0.0.1','anonymous':True,
        'authentication_create':'AUTHENTICATION_STRING','authentication_alter':'PASSWORD',
        'plugin':'caching_sha2_password','password':'changed secret','authentication_string':'native hash',
        'replace_password':'previous secret','retain_current_password':True,'discard_old_password':True,
        'active':False,'account_lock':'LOCK','password_expire':'NEVER','password_expire_days':7,
        'password_history':'3','password_reuse_days':'5','password_require_current':'OPTIONAL',
        'failed_login_attempts':3,'password_lock_time':'UNBOUNDED',
        'max_queries_per_hour':9,'max_updates_per_hour':8,'max_connections_per_hour':7,'max_user_connections':6,
        'tls_mode':'SSL','tls_cipher':'cipher','tls_issuer':'issuer','tls_subject':'subject',
        'comment':'changed comment','default_roles':[{'user':'reader','host':'localhost'}],
        'attributes':{'owned':'value'},'if_not_exists':True,'if_exists':True,
        'authentication_factors':[{'mode':'AUTHENTICATION_STRING','plugin':'auth_socket','authentication_string':'root'}],
        'factor_actions':[{'action':'ADD','factor':2,'mode':'AUTHENTICATION_STRING','plugin':'auth_socket','authentication_string':'root'}]}
    def compiled(kind,mode,draft):
        request={'resource_kind':kind,'operation_id':mode,'draft':draft,'target_resource':target}
        validation=MYSQL_ADMINISTRATION.validate(request)
        assert not validation['errors'],(kind,mode,draft,validation['errors'])
        return MYSQL_ADMINISTRATION._compile(request)['statements']
    # One role form serves roles, users and privileges (merged 2026-11-05).
    for mode in ('create','alter'):
        for field in variant_fields(load('forms/role.form.json'),'user',mode):
            name=field['field_id']
            if name=='confirmation':continue
            draft={'name':'owned','host':'localhost','password':'initial secret'} if mode=='create' else {'comment':'owned comment'}
            if name=='anonymous':draft.pop('name')
            if name in {'authentication_create','authentication_string'}:
                draft.pop('password',None);draft.update(authentication_mode='AUTHENTICATION_STRING',plugin='caching_sha2_password',authentication_string='native hash')
            if name=='authentication_alter':draft['password']='new secret'
            if name in {'retain_current_password','replace_password'}:draft['password']='new secret'
            if name=='password_expire_days':draft['password_expire']='INTERVAL'
            if name.startswith('tls_') and name!='tls_mode':draft['tls_mode']='SPECIFIED'
            if name=='attributes':draft.pop('comment',None)
            bind(draft,field,samples[name])
            result=compiled('user',mode,draft)
            assert result and result[0]['source'].startswith(mode.upper()+' USER '),name
    for field in variant_fields(load('forms/role.form.json'),'role','create'):
        draft={'name':'owned'}
        value={'name':'changed','host':'localhost','if_not_exists':True,
               'members':[{'user':'member@literal','host':'localhost'}]}[field['field_id']]
        original=compiled('role','create',draft)
        bind(draft,field,value)
        assert compiled('role','create',draft)!=original,field['field_id']


def test_every_privilege_operation_field_binds_an_accepted_native_option():
    samples={'grantees':[{'user':'changed@literal','host':'localhost'}], 'object_type':'VIEW',
        'database':'changed_db','object':'changed_object','privileges':[{'name':'UPDATE','columns':['id']}],
        'grant_option':True,'if_exists':True,'ignore_unknown_user':True,'proxy_user':'proxied',
        'proxy_host':'localhost','grant_as_user':'owner','grant_as_host':'localhost',
        'grant_as_roles_mode':'ALL','grant_as_roles':[{'user':'r','host':'%'}]}
    for operation in load('operations.json')['operations']:
        if operation['resource_kind']!='privilege':continue
        for field in operation['fields']:
            name=field['field_id']
            if name=='confirmation':continue
            base={'grantees':[{'user':'u','host':'%'}],'object_type':'TABLE','database':'db','object':'t','privileges':[{'name':'SELECT'}]}
            if name.startswith('proxy_'):
                base={'grantees':base['grantees'],'object_type':'PROXY','proxy_user':'before','proxy_host':'%'}
            if name.startswith('grant_as_'):
                base={'grantees':base['grantees'],'object_type':'GLOBAL','privileges':[{'name':'UPDATE'}],'grant_as_user':'before'}
                if name=='grant_as_roles':base['grant_as_roles_mode']='SELECTED'
            bind(base,field,samples[name])
            request={'resource_kind':'privilege','operation_id':operation['operation_id'],'draft':base}
            assert not MYSQL_ADMINISTRATION.validate(request)['errors'],name
            result=MYSQL_ADMINISTRATION._compile(request)
            assert result['statements'][0]['source'].startswith(operation['operation_id'].upper()+' '),name
    assert all(field['control']!='json' for field in load('forms/role.form.json')['fields'])
