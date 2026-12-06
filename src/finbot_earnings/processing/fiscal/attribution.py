"""Issuer identity admission and source context for model extraction and audits.

Combined reports retain model evidence and optional tagged facts for later audits.
Financial source evidence is not a publication gate; accuracy belongs to evals.
"""
from decimal import Decimal, InvalidOperation
from datetime import date, datetime
import re

from .errors import problem

_FILE_NUMBER = r'(?:001|1|002|2|333)-[0-9]{4,8}'
_HIDDEN = {'head', 'script', 'style', 'ix:header', 'ix:hidden', 'template', 'svg'}
_COMBINED = re.compile(r'\b(?:this|these|a)\s+(?:combined|joint)\s+'
    r'(?:(?:current|quarterly|annual)\s+)?(?:report|form\s+(?:8-k|10-q|10-k))\b', re.I)


def _tag(element):
    return element.tag.rsplit('}', 1)[-1].lower() if isinstance(element.tag, str) else ''


def _cover_parts(root):
    """Inspect bounded visible cover text; skip hidden XBRL context inventories."""
    remaining = 24_000
    # Iterative walk avoids another recursive pass through deeply nested HTML.
    pending = [('element', root)]
    while pending and remaining:
        kind, value = pending.pop()
        if kind == 'text':
            text = ' '.join(value.split())
            if text:
                piece = text[:remaining]
                yield piece
                remaining = max(0, remaining - len(piece) - 1)  # Include joining spaces.
            continue
        if _tag(value) in _HIDDEN:
            continue
        children = list(value)
        for child in reversed(children):
            if child.tail:
                pending.append(('text', child.tail))
            pending.append(('element', child))
        if value.text:
            pending.append(('text', value.text))


def check_attribution(root, expected_cik, ref, *, primary=True):
    """Check source metadata before it is removed from prepared model text.

    Return source context for automated extraction, including combined reports.
    Absence of metadata is never represented as positive identity verification.
    """
    ciks, names, file_numbers = set(), set(), set()
    ciks_by_context, names_by_context = {}, {}
    malformed = False
    for element in root.iter():
        if _tag(element).split(':')[-1] != 'nonnumeric':
            continue
        concept = element.attrib.get('name', '').split(':')[-1].lower()
        if concept not in {'entitycentralindexkey', 'entityregistrantname', 'entityfilenumber'}:
            continue
        text = ' '.join(''.join(element.itertext()).split())
        if concept == 'entitycentralindexkey':
            if not re.fullmatch(r'[0-9]{1,10}', text) or not int(text):
                malformed = True
            else:
                ciks.add(text.zfill(10))
                ciks_by_context.setdefault(element.attrib.get('contextref'), set()).add(text.zfill(10))
        elif concept == 'entityregistrantname':
            names.add(re.sub(r'[^\w]', '', text.casefold()))
            names_by_context.setdefault(element.attrib.get('contextref'), set()).add(text)
        elif re.fullmatch(_FILE_NUMBER, text):
            file_numbers.add(text)
    parts = list(_cover_parts(root))
    cover = ' '.join(parts)
    file_numbers.update(part for part in parts if re.fullmatch(_FILE_NUMBER, part))
    file_numbers.update(re.findall(r'Commission\s+File\s+(?:Number|No\.?)[\s:]*('
                                   + _FILE_NUMBER + r')\b', cover, re.I))
    # SEC cover file-number padding differs between visible and tagged values.
    file_numbers = {str(int(value.split('-')[0])) + '-' + value.split('-')[1] for value in file_numbers}
    details = dict(artifact_id=ref.artifact_id, filename=ref.filename,
                   observed_ciks=sorted(ciks), observed_file_numbers=sorted(file_numbers))
    if primary and (malformed or (ciks and expected_cik not in ciks)):
        raise problem('issuer_identity_mismatch', 'input', outcome='review_required', **details)
    signals = []
    if len(ciks) > 1 or len(names - {''}) > 1:
        signals.append('multiple_registrant_identities')
    if len(file_numbers) > 1:
        signals.append('multiple_commission_file_numbers')
    if (_COMBINED.search(cover)
            or re.search(r'\b(?:exact\s+names\s+of\s+registrants|this\s+report\s+combines)\b', cover, re.I)):
        signals.append('combined_report_cover')
    target_names = sorted({name for ctx, values in ciks_by_context.items()
                           if values == {expected_cik} for name in names_by_context.get(ctx, ())})
    other_names = sorted({name for ctx, values in ciks_by_context.items()
                          if values != {expected_cik} for name in names_by_context.get(ctx, ())})
    candidates, tagged = _reported_facts(root, expected_cik)
    return dict(**details, signals=signals, target_names=target_names, other_names=other_names,
                reported_eps=candidates, has_tagged_reported_eps=tagged)


def _text(element):
    return ' '.join(''.join(element.itertext()).split())


def _date(value):
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        for fmt in ('%B %d, %Y', '%b %d, %Y'):
            try:
                return datetime.strptime(value, fmt).date().isoformat()
            except ValueError:
                continue
    return None


def _reported_facts(root, expected_cik):
    """Use explicit unsegmented target EPS facts as checks, not derived EPS.

    Entity identifiers alone are insufficient: SPG partnership contexts use the
    parent's identifier plus a legal-entity dimension. Exclude dimensional facts.
    Unsupported formats/scales are not treated as verified observations.
    """
    contexts, units, focus = {}, {}, {}
    facts = []
    for element in root.iter():
        tag = _tag(element).split(':')[-1]
        concept = element.attrib.get('name', '').split(':')[-1].lower()
        if tag == 'context':
            fields = {_tag(child).split(':')[-1]: _text(child) for child in element.iter()}
            if any(_tag(child).split(':')[-1] in {'explicitmember', 'typedmember'} for child in element.iter()):
                continue
            identifier = fields.get('identifier', '')
            if identifier.isascii() and identifier.isdigit() and identifier.zfill(10) == expected_cik:
                contexts[element.attrib.get('id')] = fields
        elif tag == 'unit':
            sides = {_tag(child).split(':')[-1]: [_text(measure) for measure in child.iter()
                     if _tag(measure).split(':')[-1] == 'measure'] for child in element.iter()
                     if _tag(child).split(':')[-1] in {'unitnumerator', 'unitdenominator'}}
            numerator, denominator = sides.get('unitnumerator', []), sides.get('unitdenominator', [])
            if (len(numerator) == 1 and re.fullmatch(r'iso4217:[A-Z]{3}', numerator[0])
                    and denominator == ['xbrli:shares']):
                units[element.attrib.get('id')] = numerator[0].split(':')[-1]
        elif tag == 'nonnumeric' and concept in {'documentfiscalyearfocus', 'documentfiscalperiodfocus', 'documentperiodenddate'}:
            text = _text(element)
            focus.setdefault(concept, set()).add((_date(text) or text) if concept == 'documentperiodenddate' else text)
        elif tag == 'nonfraction' and element.attrib.get('name', '').lower() == 'us-gaap:earningspersharediluted':
            facts.append(element)
    def unique(name):
        values = focus.get(name, set())
        return next(iter(values)) if len(values) == 1 else None
    year, period, end = (unique(name) for name in ('documentfiscalyearfocus', 'documentfiscalperiodfocus', 'documentperiodenddate'))
    if not year or not re.fullmatch(r'[0-9]{4}', year) or period not in {'Q1', 'Q2', 'Q3', 'Q4', 'FY'} or not end:
        return [], False
    end = _date(end)
    if end is None:
        return [], False
    candidates = []
    for fact in facts:
        ctx = contexts.get(fact.attrib.get('contextref'))
        currency = units.get(fact.attrib.get('unitref'))
        if not ctx or not currency or ctx.get('enddate') != end or fact.attrib.get('scale', '0') != '0':
            continue
        if fact.attrib.get('format', '').split(':')[-1].lower() not in {'', 'num-dot-decimal', 'numdotdecimal', 'numcommadot'}:
            continue
        try:
            days = (date.fromisoformat(end) - date.fromisoformat(ctx['startdate'])).days + 1
            raw = _text(fact).replace(',', '').replace(' ', '')
            if not re.fullmatch(r'[-+]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)', raw):
                continue
            value = Decimal(raw)
            if fact.attrib.get('sign') == '-':
                value = -abs(value)
        except (KeyError, ValueError, InvalidOperation):
            continue
        quarterly = period != 'FY' or 60 <= days <= 110
        if not (60 <= days <= 110 if quarterly else 330 <= days <= 380):
            continue
        candidates.append(dict(value=str(value), currency=currency,
            period_type='quarterly' if quarterly else 'annual', fiscal_year=int(year),
            fiscal_quarter=(4 if period == 'FY' else int(period[-1])) if quarterly else None,
            context_id=fact.attrib.get('contextref')))
    return candidates, bool(facts)


def name_key(value):
    text = re.sub(r'\b(?:the|incorporated|inc|corporation|corp|company|co)\b', '', value.casefold())
    return re.sub(r'[^\w]', '', text)


def source_context(filing, inventory):
    identities = [item['source_identity'] for item in inventory if 'source_identity' in item]
    primary = next((item for item in identities if item['artifact_id'] == filing.primary_artifact_id), {})
    names = sorted(set(primary.get('target_names', []) + [filing.company_name]))
    return dict(issuer_cik=filing.cik, issuer_names=names,
                combined=any(item['signals'] for item in identities), documents=identities,
                artifacts={item['artifact_id']: dict(filename=item['filename'],sha256=item['sha256'],
                    kind='image' if item['filename'].rsplit('.',1)[-1].lower() in {'jpg','jpeg','png','gif'} else 'text')
                    for item in inventory})


def validate_issuer(result, expected_cik):
    """Admit schema-valid model output by explicit issuer status and CIK only.

    Evidence is retained verbatim by the adapter for audits. Quotes, financial
    wording, referenced artifacts and tagged EPS facts are not verified here.
    Structural EPS and cross-observation consistency checks remain separate.
    """
    if result['status'] != 'resolved':
        raise problem('issuer_attribution_unresolved', 'attribution', outcome='review_required')
    if result['issuer_cik'] != expected_cik:
        raise problem('attribution_issuer_mismatch', 'attribution', outcome='review_required')
    return result['extraction']
