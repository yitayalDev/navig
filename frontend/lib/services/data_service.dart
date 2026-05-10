import 'package:flutter/material.dart';
import '../models/models.dart';
import 'api_service.dart';
import '../locale_provider.dart';

/// Data service for loading campus and location data from API
class DataService {
  // All Locations - Loaded from MongoDB via API
  static List<Location> allLocations = [];

  // All Campuses
  static List<Campus> campuses = [];

  // Flag to track if data is loaded from API
  static bool isDataLoadedFromApi = false;

  // Current language
  static String currentLanguage = 'en';

  /// Load from cache (offline storage)
  static void loadFromCache(List<dynamic> cachedCampuses, List<dynamic> cachedLocations) {
    campuses = cachedCampuses.cast<Campus>();
    allLocations = cachedLocations.cast<Location>();
    isDataLoadedFromApi = false;
    debugPrint('Loaded ${allLocations.length} locations from cache');
  }

  /// Get current language code
  static String _getLanguageCode() {
    final locale = LocaleProvider.supportedLocales[LocaleProvider().selectedLanguage];
    if (locale != null) {
      return locale.languageCode;
    }
    return 'en';
  }

  /// Load locations from MongoDB API
  static Future<void> loadLocationsFromApi() async {
    final lang = _getLanguageCode();
    currentLanguage = lang;
    try {
      final data = await ApiService.getLocations(language: lang);
      print('API Response: success=${data?['success']}, campuses count=${data?['campuses']?.length}, locations count=${data?['locations']?.length}');
      if (data != null && data['success'] != true) {
        print('API error: ${data['error'] ?? 'unknown error'}');
      }
      
      if (data != null && data['success'] == true) {
        // Load locations from API
        allLocations.clear();
        campuses.clear();

        final locationsList = data['locations'] as List<dynamic>?;
        if (locationsList != null) {
          for (var loc in locationsList) {
            allLocations.add(Location.fromJson(loc as Map<String, dynamic>));
          }
        }

        // Load campuses
        final campusesData = data['campuses'] as Map<String, dynamic>?;
        print('Campuses data from API: $campusesData');
        if (campusesData != null && campusesData.isNotEmpty) {
          campuses = campusesData.entries.map((e) {
            return Campus.fromJson({
              'id': e.key,
              ...e.value as Map<String, dynamic>,
            });
          }).toList();
          print('Loaded ${campuses.length} campuses from MongoDB');
        }

        isDataLoadedFromApi = true;
        print('Loaded ${allLocations.length} locations from MongoDB');
      } else {
        print('API returned success=false or null; keeping existing cached data');
        isDataLoadedFromApi = false;
      }
    } catch (e) {
      print('Error loading locations from API: $e');
      print('Keeping existing cached data because API fetch failed');
      isDataLoadedFromApi = false;
    }
  }

  /// Load fallback data in case API fails
  static void loadFallbackData() {
    allLocations = [];
    campuses = [];
    debugPrint('Fallback seed data removed. Waiting for API/admin panel data.');
  }

  /// Get locations for a specific campus
  static List<Location> getLocationsForCampus(String campusId) {
    return allLocations.where((loc) => loc.campus == campusId).toList();
  }

  /// Get locations by category
  static List<Location> getLocationsByCategory(String category) {
    return allLocations.where((loc) => loc.category == category).toList();
  }

  /// Search locations by name
  static List<Location> searchLocations(String query) {
    final lowerQuery = query.toLowerCase();
    return allLocations
        .where((loc) => loc.name.toLowerCase().contains(lowerQuery))
        .toList();
  }
}
