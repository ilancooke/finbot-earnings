"""Identity gates and audit-only financial evidence over mocked SDK transport."""
import json

import httpx
import pytest

from finbot_earnings.processing.contracts import FilingReady
from finbot_earnings.processing.fiscal import OpenAIFiscalExtractor, load_config, make_client
from finbot_earnings.processing.fiscal.config import resource
from tests.processing_helpers import Documents, fixture, rehash


def run(body, *, cik='0000320193', response=None, image=None):
    payload, bodies = fixture()
    payload['cik'] = cik
    payload['company_name'] = 'Parent Corporation'
    primary = payload['primary_artifact_id']
    bodies[primary] = body
    next(r for r in payload['artifacts'] if r['artifact_id'] == primary)['size_bytes'] = len(body)
    if image is not None:
        artifact_id=payload['filing_id']+'/table.png'
        bodies[artifact_id]=image
        payload['artifacts'].append(dict(artifact_id=artifact_id,filename='table.png',
            s3_uri='s3://artifacts/'+artifact_id,size_bytes=len(image),content_type='image/png'))
    filing = FilingReady.parse(rehash(payload))
    calls = []
    def handler(request):
        request_body = json.loads(request.content)
        calls.append(request_body)
        value = response
        if value is None:
            value = dict(reported_diluted_eps=[], adjusted_diluted_eps=[])
            if 'issuer_cik' in request_body['text']['format']['schema']['properties']:
                value = dict(issuer_cik=cik, status='resolved', extraction=value, evidence=[])
        return httpx.Response(200, json=dict(status='completed', output=[dict(type='message',
            role='assistant', status='completed', content=[dict(type='output_text', text=json.dumps(value))])]))
    with httpx.Client(transport=httpx.MockTransport(handler)) as http:
        with make_client('synthetic-offline-key', http_client=http) as client:
            receipt = OpenAIFiscalExtractor(client).extract(filing, Documents(bodies))
    return receipt, calls


def identity(cik, name='Parent Corporation'):
    return (f'<ix:nonnumeric name="dei:EntityCentralIndexKey">{cik}</ix:nonnumeric>'
            f'<ix:nonnumeric name="dei:EntityRegistrantName">{name}</ix:nonnumeric>')


@pytest.mark.parametrize('parent,subsidiary', [
    ('0001868275','0001168165'), ('0001326160','0000017797'),
    ('0000753308','0000037634'), ('0000092122','0000003153'),
    ('0001063761','0001022344'), ('0000107263','0000099250'),
])
def test_known_co_registrant_metadata_uses_automatic_evidence_extraction(parent, subsidiary):
    body = ('<ix:header><ix:hidden>' + identity(parent) + identity(subsidiary,'Subsidiary')
        + '</ix:hidden></ix:header><h1>Parent consolidated results</h1>').encode()
    receipt, calls = run(body,cik=parent)
    assert receipt['outcome'] == 'extracted' and len(calls) == 1
    assert receipt['provider_called'] and not receipt['retryable']
    assert receipt['attribution']['status'] == 'resolved'
    assert receipt['documents'][0]['source_identity']['observed_ciks'] == sorted([parent,subsidiary])
    assert any('Issuer attribution context:' in block.get('text','') for block in calls[0]['input'][0]['content'])


@pytest.mark.parametrize('cover', [
    '<p>Commission File Number 1-14387</p><p>Commission File Number 1-13663</p>',
    '<table><tr><td>Delaware</td><td>001-14387</td><td>06-1522496</td></tr>'
    '<tr><td>Delaware</td><td>001-13663</td><td>86-0933835</td></tr></table>',
    '<p>This combined Form 10-Q is separately filed by Parent and Subsidiary.</p>',
    '<p>This combined Current Report is furnished separately by six registrants.</p>',
    '<p>This report combines the quarterly reports of the corporation and partnership.</p>',
    '<p>(Exact Names of Registrants as Specified in Their Charters)</p>',
])
def test_uri_and_other_combined_covers_do_not_depend_on_complete_xbrl(cover):
    receipt, calls = run((identity('0001067701') + cover).encode(), cik='0001067701')
    assert receipt['outcome'] == 'extracted' and len(calls) == 1




@pytest.mark.parametrize('tagged', ['9999999999', '0', 'not-a-cik', '12345678901'])
def test_mismatched_or_malformed_source_identity_is_reviewed(tagged):
    receipt,calls = run(identity(tagged).encode())
    assert receipt['outcome'] == 'review_required' and calls == []
    assert receipt['reasons'][0]['code'] == 'issuer_identity_mismatch'


@pytest.mark.parametrize('body', [
    b'<h1>Single company release without XBRL</h1><p>Consolidated results.</p>',
    (identity('320193') + identity('0000320193') + '<p>Commission File Number 001-12345</p>'
     '<p>Commission File Number 1-12345</p>').encode(),
    (identity('320193') + '<p>Our combined segment results improved.</p>'
     '<p>Registrant(s) should check the applicable box.</p>').encode(),
])
def test_single_issuer_and_ordinary_combined_segment_prose_still_reach_provider(body):
    receipt,calls = run(body)
    assert receipt['outcome'] == 'extracted' and len(calls) == 1
    assert receipt['provider_called']
    assert 'target issuer' in calls[0]['instructions']


def test_scope_instructions_preserve_historical_prompt_and_explicit_diluted_rules():
    config = load_config()
    assert config['prompt_version'] == 'eps-v7'
    prompt = resource('eps-v7.txt').decode()
    for phrase in ('operating-segment', 'partnership', 'explicitly labelled\nbasic', 'omit that metric'):
        assert phrase in prompt
    # Changing current instructions must never overwrite the historical v6 bytes.
    from hashlib import sha256
    assert sha256(resource('eps-v6.txt')).hexdigest() == '54158e06ec22a876acb0272bc1674bdd5dbf0f5a489eb7d9c8c3e65fdaf40237'


def envelope(value='2.28', *, metric='reported_diluted_eps'):
    extraction = dict(reported_diluted_eps=[], adjusted_diluted_eps=[])
    extraction[metric] = [dict(value=value,currency='USD',period_type='quarterly',fiscal_year=2026,fiscal_quarter=3)]
    return dict(issuer_cik='0000320193',status='resolved',extraction=extraction,evidence=[dict(
        metric=metric,observation_index=0,artifact_id='0000320193-26-000001/Primary.htm',
        issuer_artifact_id='0000320193-26-000001/Primary.htm',basis_artifact_id='0000320193-26-000001/Primary.htm',
        issuer_name='Parent Corporation',scope='consolidated_common_shares',basis='diluted',
        issuer_quote='Parent Corporation consolidated results',
        value_quote='Parent Corporation diluted EPS 2.28.',basis_quote='Parent Corporation diluted EPS 2.28.')])


def combined_source(*, tagged=True):
    source = (identity('0000320193') + '<p>This combined Form 10-Q covers Parent Corporation and a subsidiary.</p>'
        '<h1>Parent Corporation consolidated results</h1><p>Parent Corporation diluted EPS 2.28.</p>'
        '<p>Subsidiary diluted EPS 0.77.</p><p>Partnership diluted earnings per unit 0.88.</p>'
        '<p>Adjusted diluted EPS 2.50.</p><p>Basic adjusted EPS 2.60.</p>')
    if tagged:
        source += '''<ix:header><xbrli:context id="parent"><xbrli:entity><xbrli:identifier>0000320193</xbrli:identifier></xbrli:entity>
        <xbrli:period><xbrli:startDate>2026-07-01</xbrli:startDate><xbrli:endDate>2026-09-30</xbrli:endDate></xbrli:period></xbrli:context>
        <xbrli:context id="partnership"><xbrli:entity><xbrli:identifier>0000320193</xbrli:identifier>
        <xbrli:segment><xbrldi:explicitMember dimension="dei:LegalEntityAxis">parent:PartnershipMember</xbrldi:explicitMember></xbrli:segment></xbrli:entity>
        <xbrli:period><xbrli:startDate>2026-07-01</xbrli:startDate><xbrli:endDate>2026-09-30</xbrli:endDate></xbrli:period></xbrli:context>
        <xbrli:unit id="USDshares"><xbrli:divide><xbrli:unitNumerator><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unitNumerator>
        <xbrli:unitDenominator><xbrli:measure>xbrli:shares</xbrli:measure></xbrli:unitDenominator></xbrli:divide></xbrli:unit>
        <ix:nonnumeric name="dei:DocumentFiscalYearFocus">2026</ix:nonnumeric>
        <ix:nonnumeric name="dei:DocumentFiscalPeriodFocus">Q3</ix:nonnumeric>
        <ix:nonnumeric name="dei:DocumentPeriodEndDate">September 30, 2026</ix:nonnumeric>
        <ix:nonfraction name="us-gaap:EarningsPerShareDiluted" contextRef="parent" unitRef="USDshares">2.28</ix:nonfraction>
        <ix:nonfraction name="us-gaap:EarningsPerShareDiluted" contextRef="partnership" unitRef="USDshares">0.88</ix:nonfraction>
        </ix:header>'''
    return source.encode()


def test_combined_report_extracts_parent_eps_automatically_with_source_evidence():
    result,calls=run(combined_source(),response=envelope())
    assert result['outcome']=='extracted' and len(calls)==1
    assert result['extraction']['reported_diluted_eps'][0]['value']=='2.28'
    facts=result['documents'][0]['source_identity']['reported_eps']
    assert [f['value'] for f in facts]==['2.28']  # Partnership dimension is excluded.
    assert result['attribution']['evidence'][0]['issuer_name']=='Parent Corporation'


@pytest.mark.parametrize('case,code', [
    ('ambiguous', 'issuer_attribution_unresolved'),
    ('wrong_issuer', 'attribution_issuer_mismatch'),
])
def test_explicit_unresolved_or_wrong_issuer_still_requires_review(case, code):
    value = envelope()
    if case == 'ambiguous':
        value['status'] = 'ambiguous'
    else:
        value['issuer_cik'] = '9999999999'
    result, calls = run(combined_source(), response=value)
    assert result['outcome'] == 'review_required' and len(calls) == 1
    assert result['reasons'][0]['code'] == code
    assert result['extraction'] is None and result['attribution'] == value
    assert result['attribution_validation']['financial_evidence_checked'] is False


@pytest.mark.parametrize('case', [
    'invented_quote', 'wrong_value', 'tagged_conflict', 'partnership',
    'missing_evidence', 'basic_adjusted', 'wrong_name', 'missing_reported',
    'unknown_artifact', 'duplicate_evidence', 'unmatched_evidence_index',
])
def test_financial_evidence_is_preserved_without_blocking_schema_valid_eps(case):
    # Deliberately questionable outputs must pass admission, not financial evals.
    value = envelope()
    e = value['evidence'][0]
    if case == 'invented_quote':
        e['issuer_quote'] = 'Invented Parent Corporation statement'
    elif case == 'wrong_value':
        value['extraction']['reported_diluted_eps'][0]['value'] = '9.99'
    elif case == 'tagged_conflict':
        value['extraction']['reported_diluted_eps'][0]['value'] = '0.77'
        e['value_quote'] = 'Subsidiary diluted EPS 0.77.'
    elif case == 'partnership':
        e['value_quote'] = 'Partnership diluted earnings per unit 2.28.'
    elif case == 'missing_evidence':
        value['evidence'] = []
    elif case == 'basic_adjusted':
        adjusted = envelope('2.60', metric='adjusted_diluted_eps')
        adjusted['evidence'][0].update(value_quote='Basic adjusted EPS 2.60.',
                                      basis_quote='Adjusted diluted EPS 2.50.')
        value['extraction']['adjusted_diluted_eps'] = adjusted['extraction']['adjusted_diluted_eps']
        value['evidence'].extend(adjusted['evidence'])
    elif case == 'wrong_name':
        e['issuer_name'] = 'Subsidiary'
    elif case == 'missing_reported':
        value['extraction']['reported_diluted_eps'] = []
        value['evidence'] = []
    elif case == 'unknown_artifact':
        e['artifact_id'] = 'not-a-selected-artifact'
    elif case == 'duplicate_evidence':
        value['evidence'].append(dict(e))
    elif case == 'unmatched_evidence_index':
        e['observation_index'] = 99
    result, calls = run(combined_source(), response=value)
    assert result['outcome'] == 'extracted' and len(calls) == 1
    assert result['extraction'] == value['extraction']
    assert result['attribution'] == value
    assert result['response']['output'][0]['content'][0]['text'] == json.dumps(value)
    assert result['attribution_validation'] == dict(
        policy='issuer-identity-v1', financial_evidence_checked=False)


def test_adjusted_eps_with_explicit_diluted_basis_is_automated_without_xbrl():
    value=envelope('2.50',metric='adjusted_diluted_eps')
    value['evidence'][0].update(value_quote='Adjusted diluted EPS 2.50.',basis_quote='Adjusted diluted EPS 2.50.')
    result,calls=run(combined_source(tagged=False),response=value)
    assert result['outcome']=='extracted' and len(calls)==1


@pytest.mark.parametrize('index', [0.0, True, -1])
def test_bad_evidence_indexes_are_terminal_invalid_output_not_retryable_adapter_errors(index):
    value=envelope()
    value['evidence'][0]['observation_index']=index
    result,calls=run(combined_source(),response=value)
    assert len(calls)==1 and result['outcome']=='processing_failed'
    assert result['reasons'][0]['code']=='invalid_model_response' and not result['retryable']


def test_selected_original_image_evidence_keeps_single_call_and_visual_provenance():
    from io import BytesIO
    from base64 import b64decode
    from PIL import Image,ImageDraw
    buffer=BytesIO();image=Image.new('RGB',(400,80),'white')
    ImageDraw.Draw(image).text((5,5),'Parent Corporation diluted EPS 2.28',fill='black')
    image.save(buffer,format='PNG');raw=buffer.getvalue()
    value=envelope()
    image_id='0000320193-26-000001/table.png'
    value['evidence'][0].update(artifact_id=image_id,value_quote='Parent Corporation diluted EPS 2.28')
    result,calls=run(combined_source(tagged=False),response=value,image=raw)
    assert result['outcome']=='extracted' and len(calls)==1
    assert result['attribution']['evidence'][0]['artifact_id'] == image_id
    assert result['attribution_validation']['financial_evidence_checked'] is False
    block=next(b for b in calls[0]['input'][0]['content'] if b['type']=='input_image')
    assert b64decode(block['image_url'].split(',',1)[1])==raw
    value['evidence'][0]['artifact_id']='not-a-selected-image'
    rejected,calls=run(combined_source(tagged=False),response=value,image=raw)
    assert rejected['outcome']=='extracted' and len(calls)==1
    assert rejected['attribution']['evidence'][0]['artifact_id'] == 'not-a-selected-image'
    assert rejected['attribution_validation']['financial_evidence_checked'] is False
