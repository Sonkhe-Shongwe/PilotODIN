def dataset_counts(df: pd.DataFrame) -> dict:
    return {'rows': len(df), 'columns': len(df.columns),
            'missing_cells': int(df.isna().sum().sum()), 'exact_duplicate_rows': int(df.duplicated().sum())}


def finite_numeric(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors='coerce').replace([np.inf, -np.inf], np.nan).dropna()


def category_labels(series:pd.Series)->pd.Series:
    """Consistent display labels for categorical grouping without null collisions.

    Real categorical values can literally contain '(Missing)'. Assign null
    observations a distinct display label in that situation. All chart and
    chart-to-record group operations must call this same helper.
    """
    observed=series.dropna().astype(str)
    missing='(Missing)'
    if (observed=='(Missing)').any():
        missing='(Missing values)'
        while (observed==missing).any():
            missing+=' [null]'
    return pd.Series(
        [missing if pd.isna(value) else str(value) for value in series],
        index=series.index,dtype='object'
    )

