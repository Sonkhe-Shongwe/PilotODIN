_WRITE_OBJECTIVE = re.compile(r'\b(?:fill(?:\s+in)?|impute|delete|drop|overwrite|replace|remove|standardis[ez]|modify|change|correct|clean)\b', re.I)
_NEGATION = re.compile(r'\b(?:without|do not|don\'t|never)\s+(?:permanently\s+)?(?:fill|impute|delete|drop|overwrite|replace|remove|standardis[ez]|modify|change|correct|clean)\b', re.I)
def _write_request(objective: str)->bool:
    return bool(_WRITE_OBJECTIVE.search(_NEGATION.sub('',objective)))
