"""Native raw group admission, credential positions and filesystem grants."""
import json
from pathlib import Path
import struct
import uuid

import pytest

from pgadmin.cdeadmin.providers.mysql_family import mysql_raw_binlog_replay as native
from pgadmin.cdeadmin.providers.mysql_family.mysql_binlog_archives import BinlogArchiveError


def options(**changes):return native.options({'target_confirmation':str(uuid.uuid4()),**changes})


@pytest.mark.parametrize('extra',[{'stop_mode':[]},{'stop_mode':'before','stop_file':'../outside','stop_position':'4'},
    {'stop_mode':'after','stop_file':'native.1','stop_position':9007199254740993},{'stop_mode':'all','stop_file':'native.1'},
    {'start_file':'native.1'},{'start_file':'native.1','start_position':'18446744073709551616'},
    {'timeout_seconds':True},{'target_confirmation':'not-native'},{'path':'/outside'}])
def test_raw_options_refuse_unscoped_or_inexact_boundaries(extra):
    with pytest.raises(BinlogArchiveError):options(**extra)


def test_unsigned_file_positions_remain_decimal_strings():
    selected=options(stop_mode='before',stop_file='native.000001',stop_position='18446744073709551615',start_file='native.000001',start_position='9007199254740993')
    assert selected['stop_position']=='18446744073709551615' and selected['start_position']=='9007199254740993'


def frame(kind):return struct.pack('<IBIIIH',1,kind,101,19,0,0)


def test_native_order_group_windows_and_cross_file_after_boundary(tmp_path):
    names=['z-source.1','a-source.2']
    (tmp_path/'archive.json').write_text(json.dumps({'format':'mysql-raw-binlog@9.7.0','logs':[{'name':name} for name in names]}))
    (tmp_path/names[0]).write_bytes(b'\xfebin'+frame(15)+frame(34)+frame(16)+frame(33)+frame(16))
    (tmp_path/names[1]).write_bytes(b'\xfebin'+frame(15)+frame(42)+frame(16)+frame(34)+frame(16))
    page=native.inventory(tmp_path,offset=1,limit=2)
    assert page['total']==4 and page['more'] and [row['event_type'] for row in page['groups']]==[33,42]
    assert page['log_names']==names
    selected=options(start_file=names[1],start_position='61',stop_mode='after',stop_file=names[1],stop_position='61')
    observed=native.inventory(tmp_path,selected=selected)
    assert observed['anonymous_groups_present'] and not observed['named_groups_present']
    selected=options(stop_mode='after',stop_file=names[0],stop_position='61')
    assert native.inventory(tmp_path,selected=selected)['stop_after']['file']==names[1]
    for bad in [options(start_file=names[0],start_position='24'),options(stop_mode='before',stop_file=names[0],stop_position='24'),
                options(start_file=names[1],start_position='61',stop_mode='before',stop_file=names[0],stop_position='61')]:
        with pytest.raises(BinlogArchiveError):native.inventory(tmp_path,selected=bad)


def test_native_factor_three_is_not_shifted_into_factor_two():
    class Client:
        def _tool_secrets(self,route,seal):return seal(['one\n"\\雪','three\r'])
    route={'credential_references':{'database_password':'first','database_password_3':'third'}}
    with native.delegate_credentials(Client(),route) as lease:
        actual=lease.use(lambda view:bytes(view).decode('utf8'))
    assert actual=='[client]\npassword1="one\\n\\"\\\\雪"\npassword3="three\\r"\n'
    assert 'password2' not in actual


def test_native_reader_renders_previous_gtids_without_a_process(tmp_path):
    import struct
    from test_mysql_binlog_reader import fake_format_description,make_event
    sid=bytes.fromhex('11111111222233334444555555555555')
    body=struct.pack('<Q',1)+sid+struct.pack('<Q',2)+struct.pack('<QQ',1,6)+struct.pack('<QQ',8,9)
    data=b'\xfebin'+fake_format_description()+make_event(35,body,position=4+len(fake_format_description()))
    (tmp_path/'native.1').write_bytes(data)
    observed={'start_boundary':{'file':'native.1'}}
    assert native.previous_gtids(None,{'host':'localhost'},tmp_path,observed,tmp_path,None)=='11111111-2222-3333-4444-555555555555:1-5:8'
    (tmp_path/'native.1').write_bytes(b'\xfebin')
    with pytest.raises(BinlogArchiveError,match='refused the raw starting GTID state'):
        native.previous_gtids(None,{'host':'localhost'},tmp_path,observed,tmp_path,None)


def test_completed_decoder_does_not_prove_later_client_termination(tmp_path,monkeypatch):
    source=tmp_path/'input';source.mkdir();(source/'native.1').write_bytes(b'owned native input')
    program={'decoder':{'executable_sha256':'decoder'},'client':{'executable_sha256':'client'}}
    monkeypatch.setattr(native,'program_identity',lambda *args,**kwargs:program)
    def lost(*args,**kwargs):raise ConnectionError('Lost original SQL client observer')
    monkeypatch.setattr(native.native,'replay',lost)
    monkeypatch.setattr(native,'guard_condition',lambda *args:'1')
    class Credentials:
        def use(self,callback):return callback(b'[client]\n')
    with pytest.raises(ConnectionError) as caught:
        native.run_load(type('Client',(),{})(),{'host':'localhost'},Credentials(),source,{'server_uuid':str(uuid.uuid4())},
            {'gtid_executed':''},options(),{'start_boundary':{'position':'4','file_index':0},'log_names':['native.1']},tmp_path,program)
    assert getattr(caught.value,'observation',None) is None
