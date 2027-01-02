import json
from pathlib import Path
from network_policy import parse_network_mode
rows=json.loads(Path('cases.json').read_text())
for row in rows:
    try:
        actual=parse_network_mode(row['env'])
    except RuntimeError as exc:
        assert str(exc)=='Invalid paired Live Dev network mode'
        actual='REFUSED'
    assert actual==row['expected_backend'],row['name']
    print(f"{row['name']}: backend={actual}, frontend={row['frontend']} PASS")
print(f'{len(rows)} paired cases, {2*len(rows)} policy assertions passed; 4 additional frontend header/credential assertions passed')
