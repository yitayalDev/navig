import 'package:flutter/material.dart';

/// Campus model representing a university campus
class Campus {
  final String id;
  final String name;
  final String description;
  final String center;
  final Color color;
  final IconData icon;
  final double lat;
  final double lng;

  const Campus({
    required this.id,
    required this.name,
    required this.description,
    required this.center,
    required this.color,
    required this.icon,
    required this.lat,
    required this.lng,
  });

  /// Create a Campus from JSON map
  factory Campus.fromJson(Map<String, dynamic> json) {
    final colorValue = json['id'].toString().hashCode | 0xFF000000;
    // Prefer explicit lat/lng fields, fall back to parsing from center
    double latValue = 0;
    double lngValue = 0;
    if (json['lat'] != null && json['lng'] != null) {
      latValue = (json['lat'] is num) ? json['lat'].toDouble() : double.tryParse(json['lat'].toString()) ?? 0;
      lngValue = (json['lng'] is num) ? json['lng'].toDouble() : double.tryParse(json['lng'].toString()) ?? 0;
    } else if (json['center'] != null && json['center'].toString().contains(',')) {
      final parts = json['center'].toString().split(',');
      latValue = double.tryParse(parts[0]) ?? 0;
      lngValue = double.tryParse(parts[1]) ?? 0;
    }
    return Campus(
      id: json['id'] ?? '',
      name: json['name'] ?? '',
      description: json['description'] ?? '',
      center: json['center'] ?? '',
      lat: latValue,
      lng: lngValue,
      color: Color(colorValue),
      icon: Icons.location_city,
    );
  }

  /// Convert Campus to JSON map
  Map<String, dynamic> toJson() {
    return {
      'id': id,
      'name': name,
      'description': description,
      'center': center,
      'lat': lat,
      'lng': lng,
    };
  }
}