import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';
import '../utils/constants.dart';
import '../models/path.dart';

/// API Service for communicating with the backend server
class ApiService {
  static String? _cachedBaseUrl;

  static String _normalizeBaseUrl(String input) {
    final trimmed = input.trim();
    if (trimmed.isEmpty) {
      return AppConstants.apiBaseUrl;
    }

    final uri = Uri.tryParse(trimmed);
    if (uri != null && uri.host.isNotEmpty) {
      final scheme = uri.scheme.isEmpty ? 'http' : uri.scheme;
      if (uri.hasPort) {
        return '$scheme://${uri.host}:${uri.port}';
      }
      if (uri.scheme.isNotEmpty) {
        return '$scheme://${uri.host}';
      }
      return 'http://${uri.host}:${AppConstants.backendPort}';
    }

    final host = trimmed.replaceAll(RegExp(r'^https?://'), '').split('/').first;
    final hostParts = host.split(':');
    if (hostParts.length > 1 && int.tryParse(hostParts[1]) != null) {
      return 'http://${hostParts[0]}:${hostParts[1]}';
    }
    return 'http://$host:${AppConstants.backendPort}';
  }

  /// Load the backend URL from persisted settings, if any.
  static Future<void> initialize() async {
    final prefs = await SharedPreferences.getInstance();
    final savedBaseUrl = prefs.getString(AppConstants.backendBaseUrlKey);
    if (savedBaseUrl != null && savedBaseUrl.trim().isNotEmpty) {
      final normalized = _normalizeBaseUrl(savedBaseUrl);
      try {
        final response = await http
            .get(Uri.parse('$normalized/api/health'))
            .timeout(const Duration(seconds: 3));
        if (response.statusCode == 200) {
          _cachedBaseUrl = normalized;
          final uri = Uri.parse(_cachedBaseUrl!);
          AppConstants.setServerIpAddress(normalized);
          return;
        }
      } catch (_) {
        // Fall back to the code default when the saved URL is stale or unreachable.
      }

      _cachedBaseUrl = AppConstants.apiBaseUrl;
      await prefs.setString(AppConstants.backendBaseUrlKey, _cachedBaseUrl!);
    } else {
      _cachedBaseUrl = AppConstants.apiBaseUrl;
    }
  }

  // Use the manually configured PC IP from AppConstants.
  static String get baseUrl {
    _cachedBaseUrl ??= AppConstants.apiBaseUrl;
    return _cachedBaseUrl!;
  }

  static Future<void> setBaseUrl(String url) async {
    final normalized = _normalizeBaseUrl(url);
    _cachedBaseUrl = normalized;
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(AppConstants.backendBaseUrlKey, normalized);
    AppConstants.setServerIpAddress(normalized);
  }

  static void clearCache() {
    _cachedBaseUrl = null;
  }

  /// Health check
  static Future<bool> healthCheck() async {
    try {
      final response = await http.get(Uri.parse('$baseUrl/api/health'));
      return response.statusCode == 200;
    } catch (e) {
      return false;
    }
  }

  /// Check MongoDB connection status
  static Future<Map<String, dynamic>?> checkDatabaseConnection() async {
    try {
      final response = await http.get(Uri.parse('$baseUrl/api/health'));
      if (response.statusCode == 200) {
        final data = json.decode(response.body);
        return {
          'connected': data['database']?['mongodb'] == 'connected',
          'db_name': data['database']?['db_name'] ?? 'unknown',
          'status': data['status'] ?? 'unknown'
        };
      }
      return null;
    } catch (e) {
      return {'connected': false, 'error': e.toString()};
    }
  }

  /// Get all locations
  static Future<Map<String, dynamic>?> getLocations(
      {String language = 'en'}) async {
    try {
      final url = Uri.parse('$baseUrl/api/locations?lang=$language');
      debugPrint('[ApiService] GET $url');
      final response = await http.get(url);
      debugPrint('[ApiService] locations status: ${response.statusCode}');
      if (response.statusCode == 200) {
        final decoded = json.decode(response.body);
        if (decoded is Map<String, dynamic>) {
          return decoded;
        }
        return {
          'success': false,
          'error': 'Unexpected response format from locations endpoint',
        };
      }
      return {
        'success': false,
        'error': 'HTTP ${response.statusCode}',
        'body': response.body,
      };
    } catch (e) {
      debugPrint('[ApiService] getLocations error: $e');
      return {
        'success': false,
        'error': e.toString(),
      };
    }
  }

  /// Get all saved paths from the backend
  static Future<List<CampusPath>?> getPaths() async {
    try {
      final response = await http.get(Uri.parse('$baseUrl/api/paths'));
      if (response.statusCode == 200) {
        final data = json.decode(response.body);
        if (data['success'] == true && data['paths'] is List) {
          return List<CampusPath>.from(
            (data['paths'] as List)
                .map((path) => CampusPath.fromJson(Map<String, dynamic>.from(path))),
          );
        }
      }
      return null;
    } catch (e) {
      return null;
    }
  }

  /// Get locations by campus
  static Future<Map<String, dynamic>?> getLocationsByCampus(
      String campusId) async {
    try {
      final response =
          await http.get(Uri.parse('$baseUrl/api/locations/$campusId'));
      if (response.statusCode == 200) {
        return json.decode(response.body);
      }
      return null;
    } catch (e) {
      return null;
    }
  }

  /// Get locations by category
  static Future<Map<String, dynamic>?> getLocationsByCategory(
      String category) async {
    try {
      final response = await http
          .get(Uri.parse('$baseUrl/api/locations/category/$category'));
      if (response.statusCode == 200) {
        return json.decode(response.body);
      }
      return null;
    } catch (e) {
      return null;
    }
  }

  /// Share location to friend via bot - INSTANT VERSION
  /// Gets GPS and sends to friend immediately via Telegram
  static Future<Map<String, dynamic>?> shareLocationToFriend({
    required String senderId,
    required String friendUsername,
    required String coords,
    String locationName = 'Shared Location',
    String senderName = 'A friend',
  }) async {
    try {
      // Try instant share endpoint first
      final response = await http.post(
        Uri.parse('$baseUrl/api/instant-share'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({
          'user_id': senderId,
          'friend_username': friendUsername,
          'coords': coords,
          'location_name': locationName,
          'sender_name': senderName,
        }),
      );

      if (response.statusCode == 200) {
        return json.decode(response.body);
      }

      // Fallback to original endpoint
      final fallbackResponse = await http.post(
        Uri.parse('$baseUrl/api/share-location'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({
          'sender_id': senderId,
          'friend_username': friendUsername,
          'coords': coords,
          'location_name': locationName,
          'sender_name': senderName,
        }),
      );

      if (fallbackResponse.statusCode == 200) {
        return json.decode(fallbackResponse.body);
      }

      return {
        'success': false,
        'error': 'Failed to share location',
      };
    } catch (e) {
      return {
        'success': false,
        'error': e.toString(),
      };
    }
  }

  /// Share location via email
  static Future<Map<String, dynamic>?> shareLocationViaEmail({
    required String senderId,
    required String recipientEmail,
    required String coords,
    String locationName = 'Shared Location',
    String senderName = 'A friend',
  }) async {
    try {
      final response = await http.post(
        Uri.parse('$baseUrl/api/share-location-email'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({
          'sender_id': senderId,
          'recipient_email': recipientEmail,
          'coords': coords,
          'location_name': locationName,
          'sender_name': senderName,
        }),
      );

      if (response.statusCode == 200) {
        return json.decode(response.body);
      }

      return {
        'success': false,
        'error': 'Failed to send email',
      };
    } catch (e) {
      return {
        'success': false,
        'error': e.toString(),
      };
    }
  }

  /// Register user in the system
  static Future<bool> registerUser({
    required String userId,
    required String username,
    required String name,
  }) async {
    try {
      final response = await http.post(
        Uri.parse('$baseUrl/api/register-user'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({
          'user_id': userId,
          'username': username,
          'name': name,
        }),
      );

      return response.statusCode == 200;
    } catch (e) {
      return false;
    }
  }

  /// Check if bot requested location from the app
  static Future<Map<String, dynamic>?> checkLocationRequest(
      String userId) async {
    try {
      final response = await http.get(
        Uri.parse('$baseUrl/api/location-request?user_id=$userId'),
      );

      if (response.statusCode == 200) {
        return json.decode(response.body);
      }
      return null;
    } catch (e) {
      return null;
    }
  }

  /// Submit location to the server (after bot requested it)
  static Future<Map<String, dynamic>?> submitLocation({
    required String userId,
    required String coords,
    String locationName = 'Current Location',
  }) async {
    try {
      final response = await http.post(
        Uri.parse('$baseUrl/api/submit-location'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({
          'user_id': userId,
          'coords': coords,
          'location_name': locationName,
        }),
      );

      if (response.statusCode == 200) {
        return json.decode(response.body);
      }
      return {
        'success': false,
        'error': 'Failed to submit location',
      };
    } catch (e) {
      return {
        'success': false,
        'error': e.toString(),
      };
    }
  }

  /// Update user's location on server (so bot can get it)
  static Future<bool> updateLocation({
    required String userId,
    required String coords,
    String? telegramUsername,
  }) async {
    try {
      final response = await http.post(
        Uri.parse('$baseUrl/api/update-location'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({
          'user_id': userId,
          'username': telegramUsername,
          'coords': coords,
        }),
      );

      return response.statusCode == 200;
    } catch (e) {
      return false;
    }
  }

  /// Save Telegram user ID locally
  static Future<bool> saveTelegramUserId(String userId) async {
    try {
      final prefs = await SharedPreferences.getInstance();
      return await prefs.setString('telegram_user_id', userId);
    } catch (e) {
      return false;
    }
  }

  /// Get saved Telegram user ID
  static Future<String?> getTelegramUserId() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      return prefs.getString('telegram_user_id');
    } catch (e) {
      return null;
    }
  }

  /// Get all registered users (for selecting friend to share location)
  static Future<List<Map<String, String>>?> getUsers() async {
    try {
      final response = await http.get(Uri.parse('$baseUrl/api/users'));
      if (response.statusCode == 200) {
        final data = json.decode(response.body);
        if (data['success'] == true) {
          return List<Map<String, String>>.from(
              (data['users'] as List).map((u) => {
                    'username': u['username'] ?? '',
                    'name': u['name'] ?? 'Unknown',
                  }));
        }
      }
      return null;
    } catch (e) {
      return null;
    }
  }
}
