import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart' show Color, Icons;
import 'package:sqflite/sqflite.dart' show Database, ConflictAlgorithm, getDatabasesPath, openDatabase;
import 'package:path/path.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:connectivity_plus/connectivity_plus.dart';
import '../models/campus.dart';
import '../models/location.dart';
import '../models/path.dart';

/// Offline Storage Service
/// Handles all offline data caching and sync functionality
class OfflineStorageService {
  static final OfflineStorageService _instance = OfflineStorageService._internal();
  factory OfflineStorageService() => _instance;
  OfflineStorageService._internal();

  Database? _database;
  late SharedPreferences _prefs;
  bool _isInitialized = false;

  // Keys for SharedPreferences
  static const String KEY_LAST_SYNC = 'last_sync_timestamp';
  static const String KEY_LAST_LOCATION = 'last_known_location';
  static const String KEY_USER_PREFERENCES = 'user_preferences';
  static const String KEY_VOICE_COMMANDS = 'voice_commands_cache';
  static const String KEY_AI_CHAT_HISTORY = 'ai_chat_history';

  /// Initialize the offline storage system
  Future<void> initialize() async {
    if (_isInitialized) return;

    try {
      // Initialize SharedPreferences
      _prefs = await SharedPreferences.getInstance();

      // Initialize SQLite database (skip on web)
      if (!kIsWeb) {
        final dbPath = await getDatabasesPath();
        final path = join(dbPath, 'uog_navigator_cache.db');
        
        _database = await openDatabase(
          path,
          version: 2,
          onCreate: _createTables, // ignore: avoid_types_as_parameter_names
          onUpgrade: _upgradeDatabase,
        );
      }

      _isInitialized = true;
      debugPrint('[OfflineStorage] Initialized successfully');
    } catch (e) {
      debugPrint('[OfflineStorage] Initialization error: $e');
    }
  }

  /// Create database tables for caching
  Future<void> _createTables(Database db, int version) async {
    // Campuses table
    await db.execute('''
      CREATE TABLE campuses (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        description TEXT,
        center TEXT,
        lat REAL,
        lng REAL,
        created_at TEXT,
        updated_at TEXT
      )
    ''');

    // Locations table
    await db.execute('''
      CREATE TABLE locations (
        name TEXT PRIMARY KEY,
        category TEXT,
        campus TEXT,
        coords TEXT,
        description TEXT,
        lat REAL,
        lng REAL,
        created_at TEXT,
        updated_at TEXT
      )
    ''');

    await _createPathTable(db, version);

    // AI Chat history table
    await db.execute('''
      CREATE TABLE ai_chat_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        role TEXT,
        content TEXT,
        timestamp TEXT
      )
    ''');

    debugPrint('[OfflineStorage] Database tables created');
  }

  /// Check if device is online
  Future<bool> isOnline() async {
    try {
      final connectivityResult = await Connectivity().checkConnectivity();
      return connectivityResult != ConnectivityResult.none;
    } catch (e) {
      debugPrint('[OfflineStorage] Connectivity check error: $e');
      return false;
    }
  }

  /// Stream connectivity changes
  Stream<ConnectivityResult> get connectivityStream => Connectivity().onConnectivityChanged;

  // ============ CAMPUS OPERATIONS ============

  /// Save campuses to local cache
  Future<void> cacheCampuses(List<Campus> campuses) async {
    if (_database == null) return;

    try {
      await _database!.delete('campuses');
      
      for (final campus in campuses) {
        await _database!.insert('campuses', {
          'id': campus.id,
          'name': campus.name,
          'description': campus.description,
          'center': campus.center,
          'lat': campus.lat,
          'lng': campus.lng,
        });
      }
      
      await _updateLastSyncTime();
      debugPrint('[OfflineStorage] Cached ${campuses.length} campuses');
    } catch (e) {
      debugPrint('[OfflineStorage] Error caching campuses: $e');
    }
  }

  /// Get cached campuses
  Future<List<Campus>> getCachedCampuses() async {
    if (_database == null) return [];

    try {
      final results = await _database!.query('campuses', orderBy: 'name ASC');
      return results.map((map) {
        final id = map['id'] as String? ?? '';
        return Campus(
          id: id,
          name: map['name'] as String? ?? '',
          description: map['description'] as String? ?? '',
          center: map['center'] as String? ?? '',
          lat: (map['lat'] as num?)?.toDouble() ?? 0.0,
          lng: (map['lng'] as num?)?.toDouble() ?? 0.0,
          color: Color(id.hashCode | 0xFF000000),
          icon: Icons.location_city,
        );
      }).toList();
    } catch (e) {
      debugPrint('[OfflineStorage] Error getting cached campuses: $e');
      return [];
    }
  }

  // ============ LOCATION OPERATIONS ============

  /// Save locations to local cache
  Future<void> cacheLocations(List<Location> locations) async {
    if (_database == null) return;

    try {
      // Clear ALL locations first to avoid unique constraint issues
      await _database!.delete('locations');
      
      // Use batch insert for better performance
      final batch = _database!.batch();
      for (final location in locations) {
        batch.insert('locations', {
          'name': location.name,
          'category': location.category,
          'campus': location.campus,
          'coords': location.coords,
          'description': location.description,
          'lat': location.lat,
          'lng': location.lng,
        }, conflictAlgorithm: ConflictAlgorithm.replace);
      }
      await batch.commit(noResult: true);
      
      debugPrint('[OfflineStorage] Cached ${locations.length} locations');
    } catch (e) {
      debugPrint('[OfflineStorage] Error caching locations: $e');
    }
  }

  /// Remove all cached campus-related data from the local database.
  Future<void> clearCampusDataCache() async {
    if (_database == null) return;

    try {
      await _database!.delete('campuses');
      await _database!.delete('locations');
      await _database!.delete('paths');
      await _updateLastSyncTime();
      debugPrint('[OfflineStorage] Cleared cached campus data');
    } catch (e) {
      debugPrint('[OfflineStorage] Error clearing campus cache: $e');
    }
  }

  Future<void> _upgradeDatabase(Database db, int oldVersion, int newVersion) async {
    if (oldVersion < 2) {
      await _createPathTable(db, newVersion);
    }
  }

  Future<void> _createPathTable(Database db, int version) async {
    await db.execute('''
      CREATE TABLE IF NOT EXISTS paths (
        id TEXT PRIMARY KEY,
        from_location TEXT,
        to_location TEXT,
        path_name TEXT,
        coordinates TEXT,
        steps TEXT,
        path_type TEXT,
        total_distance REAL,
        estimated_time INTEGER,
        is_accessible INTEGER,
        is_shortcut INTEGER,
        campus TEXT,
        created_at TEXT,
        updated_at TEXT
      )
    ''');
  }

  // ============ PATH OPERATIONS ============

  /// Save paths to local cache.
  /// When replaceExisting is false, the entries are upserted without clearing
  /// the whole table.
  Future<void> cachePaths(
    List<CampusPath> paths, {
    bool replaceExisting = true,
  }) async {
    if (_database == null) return;

    try {
      if (replaceExisting) {
        await _database!.delete('paths');
      }

      final batch = _database!.batch();
      for (final path in paths) {
        batch.insert(
          'paths',
          {
            'id': path.id ?? '${path.fromLocation}_${path.toLocation}_${path.pathName}',
            'from_location': path.fromLocation,
            'to_location': path.toLocation,
            'path_name': path.pathName,
            'coordinates': jsonEncode(
              path.coordinates.map((c) => [c['lat'], c['lng']]).toList(),
            ),
            'steps': jsonEncode(path.steps.map((s) => s.toJson()).toList()),
            'path_type': path.pathType,
            'total_distance': path.totalDistance,
            'estimated_time': path.estimatedTime,
            'is_accessible': path.isAccessible ? 1 : 0,
            'is_shortcut': path.isShortcut ? 1 : 0,
            'campus': path.campus ?? '',
          },
          conflictAlgorithm: ConflictAlgorithm.replace,
        );
      }

      await batch.commit(noResult: true);
      debugPrint('[OfflineStorage] Cached ${paths.length} paths');
    } catch (e) {
      debugPrint('[OfflineStorage] Error caching paths: $e');
    }
  }

  String _normalizeLookup(String value) {
    return value.toLowerCase().replaceAll(RegExp(r'[^a-z0-9]+'), '');
  }

  bool _matchesLookup(String actual, String requested) {
    final actualKey = _normalizeLookup(actual);
    final requestedKey = _normalizeLookup(requested);

    if (actualKey.isEmpty || requestedKey.isEmpty) return false;

    return actualKey == requestedKey ||
        actualKey.contains(requestedKey) ||
        requestedKey.contains(actualKey);
  }

  CampusPath? _findMatchingCachedPath(
    List<CampusPath> paths,
    String fromLocation,
    String toLocation,
  ) {
    final normalizedFrom = _normalizeLookup(fromLocation);
    final normalizedTo = _normalizeLookup(toLocation);

    for (final path in paths) {
      final directMatch = _matchesLookup(path.fromLocation, fromLocation) &&
          _matchesLookup(path.toLocation, toLocation);
      final reverseMatch = _matchesLookup(path.fromLocation, toLocation) &&
          _matchesLookup(path.toLocation, fromLocation);
      final pathName = _normalizeLookup(path.pathName);
      final nameMatch =
          pathName.contains(normalizedFrom) && pathName.contains(normalizedTo);

      if (directMatch || reverseMatch || nameMatch) {
        return path;
      }
    }

    return null;
  }

  /// Get cached paths
  Future<List<CampusPath>> getCachedPaths({
    String? campus,
    String? fromLocation,
    String? toLocation,
  }) async {
    if (_database == null) return [];

    try {
      final where = <String>[];
      final args = <Object?>[];

      if (campus != null && campus.isNotEmpty) {
        where.add('campus = ?');
        args.add(campus);
      }
      if (fromLocation != null && fromLocation.isNotEmpty) {
        where.add('LOWER(from_location) = LOWER(?)');
        args.add(fromLocation);
      }
      if (toLocation != null && toLocation.isNotEmpty) {
        where.add('LOWER(to_location) = LOWER(?)');
        args.add(toLocation);
      }

      final results = await _database!.query(
        'paths',
        where: where.isEmpty ? null : where.join(' AND '),
        whereArgs: args.isEmpty ? null : args,
        orderBy: 'updated_at DESC, path_name ASC',
      );

      return results.map((map) {
        final coordsRaw = map['coordinates'] as String? ?? '[]';
        final stepsRaw = map['steps'] as String? ?? '[]';
        final coordsDecoded = (jsonDecode(coordsRaw) as List<dynamic>)
            .whereType<List>()
            .map((coord) {
          final lat = coord.isNotEmpty ? (coord[0] as num).toDouble() : 0.0;
          final lng = coord.length > 1 ? (coord[1] as num).toDouble() : 0.0;
          return {'lat': lat, 'lng': lng};
        }).toList();
        final stepsDecoded = (jsonDecode(stepsRaw) as List<dynamic>)
            .whereType<Map>()
            .map((step) => Map<String, dynamic>.from(step as Map))
            .toList();

        return CampusPath.fromJson({
          'id': map['id'],
          'from_location': map['from_location'],
          'to_location': map['to_location'],
          'path_name': map['path_name'],
          'coordinates': coordsDecoded
              .map((c) => [c['lat'], c['lng']])
              .toList(),
          'steps': stepsDecoded,
          'path_type': map['path_type'],
          'total_distance': map['total_distance'],
          'estimated_time': map['estimated_time'],
          'is_accessible': (map['is_accessible'] as int?) == 1,
          'is_shortcut': (map['is_shortcut'] as int?) == 1,
          'campus': map['campus'],
        });
      }).toList();
    } catch (e) {
      debugPrint('[OfflineStorage] Error getting cached paths: $e');
      return [];
    }
  }

  /// Find a cached path by locations
  Future<CampusPath?> findCachedPath(
    String fromLocation,
    String toLocation, {
    String? campus,
  }) async {
    var paths = await getCachedPaths(
      campus: campus,
      fromLocation: fromLocation,
      toLocation: toLocation,
    );

    if (paths.isNotEmpty) {
      return paths.first;
    }

    paths = await getCachedPaths(
      campus: campus,
      fromLocation: toLocation,
      toLocation: fromLocation,
    );

    if (paths.isNotEmpty) {
      return paths.first;
    }

    if (campus != null && campus.isNotEmpty) {
      final campusPaths = await getCachedPaths(campus: campus);
      final match = _findMatchingCachedPath(
        campusPaths,
        fromLocation,
        toLocation,
      );
      if (match != null) return match;
    }

    final allPaths = await getCachedPaths();
    final match = _findMatchingCachedPath(allPaths, fromLocation, toLocation);
    if (match != null) return match;

    return null;
  }

  /// Get cached locations
  Future<List<Location>> getCachedLocations({String? campus}) async {
    if (_database == null) return [];

    try {
      List<Map<String, dynamic>> results;
      
      if (campus != null) {
        results = await _database!.query(
          'locations',
          where: 'campus = ?',
          whereArgs: [campus],
          orderBy: 'name ASC',
        );
      } else {
        results = await _database!.query('locations', orderBy: 'name ASC');
      }
      
      return results.map((map) => Location(
        name: map['name'] as String,
        category: map['category'] as String,
        campus: map['campus'] as String,
        coords: map['coords'] as String,
        description: map['description'] as String,
        lat: map['lat'] as double,
        lng: map['lng'] as double,
      )).toList();
    } catch (e) {
      debugPrint('[OfflineStorage] Error getting cached locations: $e');
      return [];
    }
  }

  /// Search cached locations
  Future<List<Location>> searchCachedLocations(String query) async {
    if (_database == null) return [];

    try {
      final results = await _database!.query(
        'locations',
        where: 'name LIKE ? OR description LIKE ? OR category LIKE ?',
        whereArgs: ['%$query%', '%$query%', '%$query%'],
        orderBy: 'name ASC',
      );
      
      return results.map((map) => Location(
        name: map['name'] as String,
        category: map['category'] as String,
        campus: map['campus'] as String,
        coords: map['coords'] as String,
        description: map['description'] as String,
        lat: map['lat'] as double,
        lng: map['lng'] as double,
      )).toList();
    } catch (e) {
      debugPrint('[OfflineStorage] Error searching locations: $e');
      return [];
    }
  }

  // ============ USER PREFERENCES ============

  /// Save user preferences
  Future<void> saveUserPreferences(Map<String, dynamic> preferences) async {
    try {
      await _prefs.setString(KEY_USER_PREFERENCES, jsonEncode(preferences));
      debugPrint('[OfflineStorage] User preferences saved');
    } catch (e) {
      debugPrint('[OfflineStorage] Error saving preferences: $e');
    }
  }

  /// Get user preferences
  Map<String, dynamic>? getUserPreferences() {
    try {
      final data = _prefs.getString(KEY_USER_PREFERENCES);
      if (data != null) {
        return jsonDecode(data) as Map<String, dynamic>;
      }
    } catch (e) {
      debugPrint('[OfflineStorage] Error getting preferences: $e');
    }
    return null;
  }

  // ============ VOICE COMMANDS ============

  /// Cache voice commands
  Future<void> cacheVoiceCommands(List<Map<String, String>> commands) async {
    try {
      await _prefs.setString(KEY_VOICE_COMMANDS, jsonEncode(commands));
      debugPrint('[OfflineStorage] Voice commands cached');
    } catch (e) {
      debugPrint('[OfflineStorage] Error caching voice commands: $e');
    }
  }

  /// Get cached voice commands
  List<Map<String, String>> getCachedVoiceCommands() {
    try {
      final data = _prefs.getString(KEY_VOICE_COMMANDS);
      if (data != null) {
        final List<dynamic> decoded = jsonDecode(data);
        return decoded.map((e) => Map<String, String>.from(e)).toList();
      }
    } catch (e) {
      debugPrint('[OfflineStorage] Error getting voice commands: $e');
    }
    return [];
  }

  // ============ LAST KNOWN LOCATION ============

  /// Save last known location
  Future<void> saveLastKnownLocation(double latitude, double longitude) async {
    try {
      final location = {
        'latitude': latitude,
        'longitude': longitude,
        'timestamp': DateTime.now().toIso8601String(),
      };
      await _prefs.setString(KEY_LAST_LOCATION, jsonEncode(location));
      debugPrint('[OfflineStorage] Last location saved');
    } catch (e) {
      debugPrint('[OfflineStorage] Error saving last location: $e');
    }
  }

  /// Get last known location
  Map<String, dynamic>? getLastKnownLocation() {
    try {
      final data = _prefs.getString(KEY_LAST_LOCATION);
      if (data != null) {
        return jsonDecode(data) as Map<String, dynamic>;
      }
    } catch (e) {
      debugPrint('[OfflineStorage] Error getting last location: $e');
    }
    return null;
  }

  // ============ AI CHAT HISTORY ============

  /// Save AI chat message
  Future<void> saveChatMessage(String role, String content) async {
    if (_database == null) return;

    try {
      await _database!.insert('ai_chat_history', {
        'role': role,
        'content': content,
        'timestamp': DateTime.now().toIso8601String(),
      });
      
      // Keep only last 100 messages
      await _database!.rawDelete('''
        DELETE FROM ai_chat_history 
        WHERE id NOT IN (
          SELECT id FROM ai_chat_history ORDER BY timestamp DESC LIMIT 100
        )
      ''');
    } catch (e) {
      debugPrint('[OfflineStorage] Error saving chat message: $e');
    }
  }

  /// Get AI chat history
  Future<List<Map<String, String>>> getChatHistory() async {
    if (_database == null) return [];

    try {
      final results = await _database!.query(
        'ai_chat_history',
        orderBy: 'timestamp ASC',
      );
      
      return results.map((map) => {
        'role': map['role'] as String,
        'content': map['content'] as String,
        'timestamp': map['timestamp'] as String,
      }).toList();
    } catch (e) {
      debugPrint('[OfflineStorage] Error getting chat history: $e');
      return [];
    }
  }

  /// Clear chat history
  Future<void> clearChatHistory() async {
    if (_database == null) return;

    try {
      await _database!.delete('ai_chat_history');
      debugPrint('[OfflineStorage] Chat history cleared');
    } catch (e) {
      debugPrint('[OfflineStorage] Error clearing chat history: $e');
    }
  }

  // ============ SYNC STATUS ============

  /// Update last sync time
  Future<void> _updateLastSyncTime() async {
    await _prefs.setInt(KEY_LAST_SYNC, DateTime.now().millisecondsSinceEpoch);
  }

  /// Get last sync time
  DateTime? getLastSyncTime() {
    final timestamp = _prefs.getInt(KEY_LAST_SYNC);
    if (timestamp != null) {
      return DateTime.fromMillisecondsSinceEpoch(timestamp);
    }
    return null;
  }

  /// Check if data needs refresh (older than 24 hours)
  bool needsRefresh() {
    final lastSync = getLastSyncTime();
    if (lastSync == null) return true;
    
    final difference = DateTime.now().difference(lastSync);
    return difference.inHours >= 24;
  }

  // ============ CLEANUP ============

  /// Clear all cached data
  Future<void> clearAllCache() async {
    if (_database == null) return;

    try {
      await _database!.delete('campuses');
      await _database!.delete('locations');
      await _database!.delete('paths');
      await _database!.delete('ai_chat_history');
      await _prefs.remove(KEY_LAST_SYNC);
      await _prefs.remove(KEY_LAST_LOCATION);
      debugPrint('[OfflineStorage] All cache cleared');
    } catch (e) {
      debugPrint('[OfflineStorage] Error clearing cache: $e');
    }
  }
}
