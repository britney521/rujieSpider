from typing import Any, Dict, Iterable, List, Sequence, Tuple, Union

from core.models import Item


FieldSpec = Union[str, Tuple[str, str], Dict[str, Any]]


def _parse_field_spec(spec: FieldSpec) -> Tuple[str, str, Any]:
    if isinstance(spec, str):
        return spec, spec, None

    if isinstance(spec, (tuple, list)):
        if len(spec) < 2:
            raise ValueError(f"Invalid field spec tuple: {spec}")
        source = str(spec[0])
        target = str(spec[1])
        default = spec[2] if len(spec) > 2 else None
        return source, target, default

    if isinstance(spec, dict):
        source = spec.get("source") or spec.get("field") or spec.get("name")
        if not source:
            raise ValueError(f"Invalid field spec dict, missing source: {spec}")
        target = spec.get("target") or spec.get("alias") or source
        default = spec.get("default")
        return str(source), str(target), default

    raise ValueError(f"Unsupported field spec type: {type(spec)}")


def item_to_record(item: Item, field_specs: Sequence[FieldSpec] = ()) -> Dict[str, Any]:
    raw: Dict[str, Any] = dict(item.data)
    if item.source_url:
        raw["_source_url"] = item.source_url

    if not field_specs:
        return raw

    record: Dict[str, Any] = {}
    for spec in field_specs:
        source, target, default = _parse_field_spec(spec)
        record[target] = raw.get(source, default)
    return record


def field_spec_targets(field_specs: Iterable[FieldSpec]) -> List[str]:
    targets: List[str] = []
    for spec in field_specs:
        _, target, _ = _parse_field_spec(spec)
        targets.append(target)
    return targets
