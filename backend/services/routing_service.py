import requests
from typing import List, Dict, Tuple, Optional

class OSRMRoutingService:
    """OSRM-based routing service for pedestrian navigation"""
    
    _instance = None
    _base_url = "http://router.project-osrm.org"
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def get_route(self, start_lng: float, start_lat: float, 
                  end_lng: float, end_lat: float,
                  profile: str = "foot") -> Optional[Dict]:
        """
        Get route from OSRM
        
        Args:
            start_lng: Start longitude
            start_lat: Start latitude
            end_lng: End longitude
            end_lat: End latitude
            profile: Routing profile (foot, car, bike)
            
        Returns:
            Dictionary with route geometry, distance, duration, and steps
        """
        try:
            url = f"{self._base_url}/route/v1/{profile}/{start_lng},{start_lat};{end_lng},{end_lat}"
            params = {
                'overview': 'full',
                'geometries': 'geojson',
                'steps': 'true',
                'overview': 'simplified'
            }
            
            response = requests.get(url, params=params, timeout=10)
            
            if response.status_code != 200:
                return None
                
            data = response.json()
            
            if data.get('code') != 'Ok' or not data.get('routes'):
                return None
                
            route = data['routes'][0]
            
            # Parse geometry
            geometry = route['geometry']['coordinates']
            
            # Convert to [lat, lng] format for frontend
            path_points = [[coord[1], coord[0]] for coord in geometry]
            
            # Parse steps for turn-by-turn instructions
            steps = []
            for leg in route.get('legs', []):
                for step in leg.get('steps', []):
                    instruction = step.get('maneuver', {}).get('instruction', '')
                    if not instruction:
                        # Generate instruction from maneuver type
                        maneuver_type = step.get('maneuver', {}).get('type', '')
                        maneuver_modifier = step.get('maneuver', {}).get('modifier', '')
                        instruction = self._generate_instruction(maneuver_type, maneuver_modifier)
                        if step.get('name'):
                            instruction += f" onto {step['name']}"
                    
                    steps.append({
                        'instruction': instruction,
                        'distance': step.get('distance', 0),
                        'duration': step.get('duration', 0),
                        'start_location': [step['maneuver']['location'][1], step['maneuver']['location'][0]],
                        'end_location': [step.get('way_points', [{}])[-1].get('location', [0, 0])[1] if step.get('way_points') else end_lat, 
                                        step.get('way_points', [{}])[-1].get('location', [0, 0])[0] if step.get('way_points') else end_lng],
                        'maneuver': step.get('maneuver', {}).get('type', '') + (step.get('maneuver', {}).get('modifier', '') or '')
                    })
            
            return {
                'geometry': path_points,
                'distance': route['distance'],
                'duration': route['duration'],
                'steps': steps
            }
            
        except Exception as e:
            print(f"OSRM routing error: {e}")
            return None
    
    def _generate_instruction(self, maneuver_type: str, modifier: str) -> str:
        """Generate human-readable instruction from maneuver"""
        instructions = {
            'depart': 'Start walking',
            'arrive': 'You have arrived',
            'turn': f'Turn {modifier}' if modifier else 'Turn',
            'new name': 'Continue',
            'depart': 'Start',
            'end of road': f'Turn {modifier}' if modifier else 'Turn',
            'merge': 'Merge',
            'on ramp': 'Take the ramp',
            'off ramp': 'Take the exit',
            'fork': f'Keep {modifier}' if modifier else 'Keep going',
            'end of road': 'Turn',
            'continue': 'Continue straight',
            'roundabout': 'Enter roundabout',
            'rotary': 'Enter rotary',
            'roundabout turn': 'Exit roundabout',
            'notification': 'Note',
            'exit roundabout': 'Exit roundabout'
        }
        
        return instructions.get(maneuver_type, maneuver_type.replace('-', ' ').title())


# Singleton instance
osrm_service = OSRMRoutingService()