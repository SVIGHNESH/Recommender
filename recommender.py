import pandas as pd
import numpy as np
import re
from sklearn.preprocessing import StandardScaler
from sklearn.metrics.pairwise import cosine_similarity


TRANSPORT_MAP = {
    'flight': 'Flight',
    'plane': 'Flight',
    'airplane': 'Flight',
    'train': 'Train',
    'bus': 'Bus',
    'car rental': 'Car',
    'car': 'Car',
    'subway': 'Subway',
    'ferry': 'Ferry',
}

DEST_ALIASES = {
    'new york city': 'New York',
    'nyc': 'New York',
    'honolulu': 'Honolulu',
}


class DataCleaner:
    def __init__(self, filepath):
        self.filepath = filepath
        self.df = None

    def load(self):
        self.df = pd.read_csv(self.filepath)
        return self

    def clean(self):
        df = self.df.copy()
        df = df.dropna(how='all').reset_index(drop=True)

        for col in ['Accommodation cost', 'Transportation cost']:
            df[col] = df[col].apply(self._clean_currency)

        df['Destination'] = df['Destination'].apply(self._clean_destination)
        df['Transportation type'] = df['Transportation type'].apply(self._clean_transport)
        df['Accommodation type'] = df['Accommodation type'].str.strip().str.title()

        for col in ['Traveler name', 'Traveler nationality', 'Traveler gender']:
            df[col] = df[col].str.strip().str.title()

        df = df.dropna(subset=['Destination']).reset_index(drop=True)

        # Normalize gender to Male/Female
        df['Traveler gender'] = df['Traveler gender'].str.lower().map({
            'm': 'Male', 'male': 'Male', 'f': 'Female', 'female': 'Female'
        }).fillna(df['Traveler gender'])

        self.df = df
        return self

    @staticmethod
    def _clean_currency(value):
        if pd.isna(value):
            return np.nan
        cleaned = re.sub(r'[\$,USD\s"\']', '', str(value))
        try:
            return float(cleaned)
        except ValueError:
            return np.nan

    @staticmethod
    def _clean_destination(value):
        if pd.isna(value):
            return value
        value = str(value).strip()
        if ',' in value:
            value = value.split(',')[0].strip()
        alias_lookup = value.strip().lower()
        if alias_lookup in DEST_ALIASES:
            return DEST_ALIASES[alias_lookup]
        return value

    @staticmethod
    def _clean_transport(value):
        if pd.isna(value):
            return value
        key = str(value).strip().lower()
        return TRANSPORT_MAP.get(key, key.title())

    def get_cleaned_data(self):
        return self.df


class FeatureEngineer:
    def __init__(self, df):
        self.df = df
        self.destination_profiles = None
        self.feature_matrix = None
        self.destinations = None

    def build_profiles(self):
        df = self.df.copy()
        df['Total cost'] = df['Accommodation cost'].fillna(0) + df['Transportation cost'].fillna(0)

        profiles = []
        for dest, group in df.groupby('Destination'):
            n = len(group)
            profile = {
                'destination': dest,
                'total_trips': n,
                'avg_total_cost': group['Total cost'].mean(),
                'avg_accommodation_cost': group['Accommodation cost'].mean(),
                'avg_transportation_cost': group['Transportation cost'].mean(),
                'avg_duration': group['Duration (days)'].mean(),
                'avg_age': group['Traveler age'].mean(),
                'gender_male_ratio': (group['Traveler gender'] == 'Male').mean(),
            }

            for acc_type in sorted(df['Accommodation type'].dropna().unique()):
                key = f'acc_{acc_type.lower().replace(" ", "_")}'
                profile[key] = (group['Accommodation type'] == acc_type).mean()

            for trans_type in sorted(df['Transportation type'].dropna().unique()):
                key = f'trans_{trans_type.lower().replace(" ", "_")}'
                profile[key] = (group['Transportation type'] == trans_type).mean()

            profiles.append(profile)

        self.destination_profiles = pd.DataFrame(profiles).fillna(0)
        self.destinations = self.destination_profiles['destination'].tolist()
        return self

    def get_feature_matrix(self):
        df = self.destination_profiles.copy()
        numerical_cols = [
            'avg_total_cost', 'avg_accommodation_cost', 'avg_transportation_cost',
            'avg_duration', 'avg_age', 'total_trips',
        ]
        numerical_cols = [c for c in numerical_cols if c in df.columns]
        ratio_cols = [c for c in df.columns if c not in numerical_cols + ['destination']]

        scaler = StandardScaler()
        X_num = scaler.fit_transform(df[numerical_cols].values)
        X_ratios = df[ratio_cols].values
        X = np.hstack([X_num, X_ratios])

        self.feature_matrix = X
        return X, scaler


class Recommender:
    def __init__(self, df):
        self.df = df
        self.fe = FeatureEngineer(df)
        self.similarity_matrix = None
        self.destinations = None

    def fit(self):
        self.fe.build_profiles()
        X, _ = self.fe.get_feature_matrix()
        self.similarity_matrix = cosine_similarity(X)
        self.destinations = self.fe.destinations
        return self

    def _resolve_destination(self, name):
        exact = [d for d in self.destinations if d.lower() == name.lower()]
        if exact:
            return exact[0]
        partial = [d for d in self.destinations if name.lower() in d.lower()]
        if partial:
            return partial[0]
        return None

    def recommend(self, destination, top_n=5):
        dest = self._resolve_destination(destination)
        if dest is None:
            sample = sorted(self.destinations)[:10]
            return None, f"Destination '{destination}' not found. Try: {', '.join(sample)}..."

        idx = self.destinations.index(dest)
        scores = list(enumerate(self.similarity_matrix[idx]))
        scores = sorted(scores, key=lambda x: x[1], reverse=True)
        scores = [(i, s) for i, s in scores if i != idx][:top_n]

        results = []
        for i, score in scores:
            p = self.fe.destination_profiles.iloc[i]
            acc_cols = [c for c in p.index if c.startswith('acc_')]
            trans_cols = [c for c in p.index if c.startswith('trans_')]

            best_acc = max(acc_cols, key=lambda c: p[c]).replace('acc_', '').replace('_', ' ').title() if acc_cols else 'N/A'
            best_trans = max(trans_cols, key=lambda c: p[c]).replace('trans_', '').replace('_', ' ').title() if trans_cols else 'N/A'

            results.append({
                'destination': self.destinations[i],
                'similarity': round(score, 3),
                'avg_total_cost': round(p['avg_total_cost'], 2),
                'avg_duration': round(p['avg_duration'], 1),
                'total_trips': int(p['total_trips']),
                'common_accommodation': best_acc,
                'common_transport': best_trans,
            })

        return results, None

    def list_destinations(self):
        return sorted(self.destinations)

    def destination_info(self, destination):
        dest = self._resolve_destination(destination)
        if dest is None:
            return None, f"Destination '{destination}' not found."
        idx = self.destinations.index(dest)
        p = self.fe.destination_profiles.iloc[idx]

        acc_cols = sorted(c for c in p.index if c.startswith('acc_'))
        trans_cols = sorted(c for c in p.index if c.startswith('trans_'))

        info = {
            'destination': dest,
            'total_trips': int(p['total_trips']),
            'avg_total_cost': round(p['avg_total_cost'], 2),
            'avg_accommodation_cost': round(p['avg_accommodation_cost'], 2),
            'avg_transportation_cost': round(p['avg_transportation_cost'], 2),
            'avg_duration': round(p['avg_duration'], 1),
            'avg_age': round(p['avg_age'], 1),
            'gender_male_ratio': round(p['gender_male_ratio'], 2),
            'accommodation_breakdown': {
                c.replace('acc_', '').replace('_', ' ').title(): round(p[c], 2)
                for c in acc_cols if p[c] > 0
            },
            'transport_breakdown': {
                c.replace('trans_', '').replace('_', ' ').title(): round(p[c], 2)
                for c in trans_cols if p[c] > 0
            },
        }

        return info, None

    def overall_stats(self):
        df = self.df

        gender_counts = df['Traveler gender'].value_counts().to_dict()
        total_budget = df['Accommodation cost'].fillna(0) + df['Transportation cost'].fillna(0)

        stats = {
            'total_trips': len(df),
            'unique_destinations': df['Destination'].nunique(),
            'gender_counts': {str(k): int(v) for k, v in gender_counts.items()},
            'avg_total_budget': round(total_budget.mean(), 2),
            'avg_duration': round(df['Duration (days)'].mean(), 1),
            'avg_age': round(df['Traveler age'].mean(), 1),
            'accommodation_counts': df['Accommodation type'].value_counts().to_dict(),
            'transportation_counts': df['Transportation type'].value_counts().to_dict(),
            'top_destinations': df['Destination'].value_counts().head(10).to_dict(),
        }

        return stats
