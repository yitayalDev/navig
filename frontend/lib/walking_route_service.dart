import 'dart:math';
import 'dart:convert';
import 'package:http/http.dart' as http;
import 'package:flutter/foundation.dart';
import 'services/offline_storage_service.dart';
import 'shortest_path_service.dart';
import 'models/path.dart';
import 'utils/constants.dart';

/// Result of a walking route calculation
class WalkingRouteResult {
  final List<Map<String, double>> path; // List of lat,lng points
  final List<RouteStep> steps; // Turn-by-turn steps
  final double totalDistanceMeters;
  final int estimatedTimeSeconds;
  final String? error;

  WalkingRouteResult({
    required this.path,
    required this.steps,
    required this.totalDistanceMeters,
    required this.estimatedTimeSeconds,
    this.error,
  });

  bool get isValid => error == null && path.isNotEmpty;

  String get formattedDistance =>
      ShortestPathAlgorithm.formatDistance(totalDistanceMeters);

  String get formattedTime {
    final minutes = (estimatedTimeSeconds / 60).ceil();
    if (minutes < 1) return 'Less than 1 min';
    if (minutes == 1) return '1 min';
    return '$minutes mins';
  }
}

/// A single step in the walking route
class RouteStep {
  final String instruction;
  final double distanceMeters;
  final double startLat;
  final double startLng;
  final double endLat;
  final double endLng;
  final String? maneuver; // turn type: turn-left, turn-right, etc.

  RouteStep({
    required this.instruction,
    required this.distanceMeters,
    required this.startLat,
    required this.startLng,
    required this.endLat,
    required this.endLng,
    this.maneuver,
  });

  String get formattedDistance =>
      ShortestPathAlgorithm.formatDistance(distanceMeters);
}

/// Service for getting walking directions from Google Maps or OSRM
/// and calculating shortest pedestrian paths
class WalkingRouteService {
  static final WalkingRouteService _instance = WalkingRouteService._internal();
  factory WalkingRouteService() => _instance;
  WalkingRouteService._internal();

  final OfflineStorageService _offlineStorage = OfflineStorageService();

  // Google Maps API Key
  static const String _apiKey = 'AIzaSyDxb9fKkpWmrupnMt0ijKGJi9pgILbLoPE';
  static const String _googleBaseUrl = 'https://maps.googleapis.com/maps/api';
  static const String _osrmBaseUrl = 'http://router.project-osrm.org';

  // Base URL for custom path API
  static String get _customPathBaseUrl => AppConstants.apiBaseUrl;

  Future<WalkingRouteResult> getGraphRoute({
    required double startLat,
    required double startLng,
    required String destinationName,
    String? campusId,
  }) async {
    try {
      final query = <String, String>{
        'start_lat': startLat.toString(),
        'start_lng': startLng.toString(),
        'destination_name': destinationName,
      };
      if (campusId != null && campusId.isNotEmpty) {
        query['campus_id'] = campusId;
      }

      final url = Uri.parse('$_customPathBaseUrl/api/graph-route')
          .replace(queryParameters: query);

      debugPrint('=== GRAPH ROUTE REQUEST ===');
      debugPrint('Destination: $destinationName');
      debugPrint('Campus: ${campusId ?? "auto"}');
      debugPrint('URL: $url');

      final response = await http.get(url).timeout(
            const Duration(seconds: 20),
            onTimeout: () => throw Exception('Graph route request timeout'),
          );

      debugPrint('Graph response status: ${response.statusCode}');
      debugPrint('Graph response body: ${response.body}');

      if (response.statusCode != 200) {
        return WalkingRouteResult(
          path: [],
          steps: [],
          totalDistanceMeters: 0,
          estimatedTimeSeconds: 0,
          error: 'Graph route HTTP error: ${response.statusCode}',
        );
      }

      final data = json.decode(response.body);
      if (!data['success']) {
        return WalkingRouteResult(
          path: [],
          steps: [],
          totalDistanceMeters: 0,
          estimatedTimeSeconds: 0,
          error: data['error'] ?? 'Graph route not found',
        );
      }

      final rawPathData = data['path'];
      if (rawPathData is! Map<String, dynamic>) {
        return WalkingRouteResult(
          path: [],
          steps: [],
          totalDistanceMeters: 0,
          estimatedTimeSeconds: 0,
          error: 'Invalid graph route payload',
        );
      }

      final campusPath = CampusPath.fromJson(rawPathData);
      if (campusPath.coordinates.isEmpty) {
        return WalkingRouteResult(
          path: [],
          steps: [],
          totalDistanceMeters: 0,
          estimatedTimeSeconds: 0,
          error: 'Empty graph route geometry',
        );
      }

      try {
        await _offlineStorage.cachePaths(
          [campusPath],
          replaceExisting: false,
        );
      } catch (cacheError) {
        debugPrint('Graph route cache warning: $cacheError');
      }

      return WalkingRouteResult(
        path: List<Map<String, double>>.from(campusPath.coordinates),
        steps: campusPath.steps
            .map(
              (step) => RouteStep(
                instruction: step.instruction,
                distanceMeters: step.distance.toDouble(),
                startLat: step.startLat,
                startLng: step.startLng,
                endLat: step.endLat,
                endLng: step.endLng,
              ),
            )
            .toList(),
        totalDistanceMeters: campusPath.totalDistance.toDouble(),
        estimatedTimeSeconds: campusPath.estimatedTime * 60,
      );
    } catch (e) {
      debugPrint('=== GRAPH ROUTE ERROR ===');
      debugPrint('Error: $e');
      return WalkingRouteResult(
        path: [],
        steps: [],
        totalDistanceMeters: 0,
        estimatedTimeSeconds: 0,
        error: e.toString(),
      );
    }
  }

  /// Get route from custom path database
  Future<WalkingRouteResult> getCustomPathRoute({
    required String fromLocation,
    required String toLocation,
  }) async {
    try {
      final fromEncoded = fromLocation.replaceAll(' ', '_');
      final toEncoded = toLocation.replaceAll(' ', '_');

      final url = Uri.parse('$_customPathBaseUrl/api/path/$fromEncoded/$toEncoded');

      debugPrint('=== CUSTOM PATH REQUEST ===');
      debugPrint('From: $fromLocation (encoded: $fromEncoded)');
      debugPrint('To: $toLocation (encoded: $toEncoded)');
      debugPrint('URL: $url');

      final response = await http.get(url).timeout(
            const Duration(seconds: 20),
            onTimeout: () => throw Exception('Custom path request timeout'),
          );

      debugPrint('Response status: ${response.statusCode}');
      debugPrint('Response body: ${response.body}');

      if (response.statusCode != 200) {
        debugPrint('Custom path HTTP error: ${response.statusCode}');
        return WalkingRouteResult(
          path: [],
          steps: [],
          totalDistanceMeters: 0,
          estimatedTimeSeconds: 0,
          error: 'Custom path HTTP error: ${response.statusCode}',
        );
      }

      /// Get route from OSRM (Open Source Routing Machine)

      final data = json.decode(response.body);

      if (!data['success']) {
        debugPrint('Custom path API returned success=false: ${data['error']}');
        return WalkingRouteResult(
          path: [],
          steps: [],
          totalDistanceMeters: 0,
          estimatedTimeSeconds: 0,
          error: data['error'] ?? 'Custom path not found',
        );
      }

      final rawPathData = data['path'];
      if (rawPathData is! Map<String, dynamic>) {
        debugPrint('Custom path payload missing valid "path" object');
        return WalkingRouteResult(
          path: [],
          steps: [],
          totalDistanceMeters: 0,
          estimatedTimeSeconds: 0,
          error: 'Invalid custom path payload',
        );
      }

      final campusPath = CampusPath.fromJson(rawPathData);
      final geometry = campusPath.coordinates;

      debugPrint('Path data received: geometry length=${geometry.length}');

      if (geometry.isEmpty) {
        debugPrint('Empty geometry received');
        return WalkingRouteResult(
          path: [],
          steps: [],
          totalDistanceMeters: 0,
          estimatedTimeSeconds: 0,
          error: 'Empty geometry',
        );
      }

       final pathPoints = List<Map<String, double>>.from(geometry);
      
      // Create RouteStep from the geometry points and PathStep objects
      // PathStep objects were already created from the API response (may be from string or object)
      final routeSteps = <RouteStep>[];
      
      for (int i = 0; i < campusPath.steps.length; i++) {
        final step = campusPath.steps[i];

        final startIndex = i < pathPoints.length ? i : pathPoints.length - 1;
        final endIndex = i < pathPoints.length - 1 ? i + 1 : pathPoints.length - 1;
        final startPoint = pathPoints[startIndex];
        final endPoint = pathPoints[endIndex];

        final distance = step.distance > 0
            ? step.distance.toDouble()
            : ShortestPathAlgorithm.calculateDistance(
                startPoint['lat']!,
                startPoint['lng']!,
                endPoint['lat']!,
                endPoint['lng']!,
              );

        routeSteps.add(
          RouteStep(
            instruction: step.instruction,
            distanceMeters: distance,
            startLat: startPoint['lat']!,
            startLng: startPoint['lng']!,
            endLat: endPoint['lat']!,
            endLng: endPoint['lng']!,
          ),
        );
      }

      debugPrint('Steps received: ${routeSteps.length}');

      debugPrint('=== CUSTOM PATH SUCCESS ===');
      debugPrint('Points: ${pathPoints.length}');
      debugPrint('Steps: ${routeSteps.length}');
      debugPrint('Distance: ${campusPath.totalDistance}m');
      debugPrint('Duration: ${campusPath.estimatedTime} min');

      try {
        await _offlineStorage.cachePaths(
          [campusPath],
          replaceExisting: false,
        );
      } catch (cacheError) {
        debugPrint('Custom path cache warning: $cacheError');
      }

      return WalkingRouteResult(
        path: pathPoints,
        steps: routeSteps,
        totalDistanceMeters: campusPath.totalDistance.toDouble(),
        estimatedTimeSeconds: campusPath.estimatedTime * 60,
      );
    } catch (e) {
      debugPrint('=== CUSTOM PATH ERROR ===');
      debugPrint('Error: $e');
      return WalkingRouteResult(
        path: [],
        steps: [],
        totalDistanceMeters: 0,
        estimatedTimeSeconds: 0,
        error: e.toString(),
      );
    }
  }

  /// Calculate shortest path using our own algorithm (Dijkstra)
  /// This uses the campus waypoints we have in the database
  WalkingRouteResult calculateShortestPath({
    required double startLat,
    required double startLng,
    required double endLat,
    required double endLng,
    required List<Map<String, double>> waypoints,
  }) {
    final path = ShortestPathAlgorithm.findShortestPath(
      startLat,
      startLng,
      endLat,
      endLng,
      waypoints,
    );

    // Calculate total distance
    double totalDistance = 0;
    for (int i = 1; i < path.length; i++) {
      totalDistance += ShortestPathAlgorithm.calculateDistance(
        path[i - 1]['lat']!,
        path[i - 1]['lng']!,
        path[i]['lat']!,
        path[i]['lng']!,
      );
    }

    final time = ShortestPathAlgorithm.estimateWalkingTime(totalDistance);

    return WalkingRouteResult(
      path: path,
      steps: _generateStepsFromPath(path),
      totalDistanceMeters: totalDistance,
      estimatedTimeSeconds: time * 60,
    );
  }

  WalkingRouteResult _buildRouteFromPath({
    required List<Map<String, double>> path,
    String? destinationName,
  }) {
    if (path.isEmpty) {
      return WalkingRouteResult(
        path: const [],
        steps: const [],
        totalDistanceMeters: 0,
        estimatedTimeSeconds: 0,
        error: 'Empty route path',
      );
    }

    final steps = _generateStepsFromPath(path, destinationName: destinationName);
    double totalDistance = 0;
    for (int i = 1; i < path.length; i++) {
      totalDistance += ShortestPathAlgorithm.calculateDistance(
        path[i - 1]['lat']!,
        path[i - 1]['lng']!,
        path[i]['lat']!,
        path[i]['lng']!,
      );
    }

    return WalkingRouteResult(
      path: path,
      steps: steps,
      totalDistanceMeters: totalDistance,
      estimatedTimeSeconds: ShortestPathAlgorithm.estimateWalkingTime(totalDistance) * 60,
    );
  }

  List<RouteStep> _generateStepsFromPath(
    List<Map<String, double>> path, {
    String? destinationName,
  }) {
    if (path.length < 2) {
      return [];
    }

    final steps = <RouteStep>[];
    steps.add(
      RouteStep(
        instruction: 'Start walking',
        distanceMeters: 0,
        startLat: path.first['lat']!,
        startLng: path.first['lng']!,
        endLat: path.length > 1 ? path[1]['lat']! : path.first['lat']!,
        endLng: path.length > 1 ? path[1]['lng']! : path.first['lng']!,
      ),
    );

    for (int i = 1; i < path.length - 1; i++) {
      final prev = path[i - 1];
      final curr = path[i];
      final next = path[i + 1];

      final bearing1 = _bearing(
        prev['lat']!,
        prev['lng']!,
        curr['lat']!,
        curr['lng']!,
      );
      final bearing2 = _bearing(
        curr['lat']!,
        curr['lng']!,
        next['lat']!,
        next['lng']!,
      );

      double angleDiff = bearing2 - bearing1;
      while (angleDiff <= -180) angleDiff += 360;
      while (angleDiff > 180) angleDiff -= 360;

      String instruction;
      if (angleDiff.abs() < 15) {
        instruction = 'Continue straight';
      } else if (angleDiff < -45) {
        instruction = 'Turn left';
      } else if (angleDiff > 45) {
        instruction = 'Turn right';
      } else if (angleDiff < 0) {
        instruction = 'Bear left';
      } else {
        instruction = 'Bear right';
      }

      final segmentDistance = ShortestPathAlgorithm.calculateDistance(
        curr['lat']!,
        curr['lng']!,
        next['lat']!,
        next['lng']!,
      );

      steps.add(
        RouteStep(
          instruction: instruction,
          distanceMeters: segmentDistance,
          startLat: curr['lat']!,
          startLng: curr['lng']!,
          endLat: next['lat']!,
          endLng: next['lng']!,
        ),
      );
    }

    steps.add(
      RouteStep(
        instruction: destinationName != null && destinationName.isNotEmpty
            ? 'You have arrived at $destinationName'
            : 'You have arrived',
        distanceMeters: 0,
        startLat: path.last['lat']!,
        startLng: path.last['lng']!,
        endLat: path.last['lat']!,
        endLng: path.last['lng']!,
      ),
    );

    return steps;
  }

  double _bearing(double lat1, double lng1, double lat2, double lng2) {
    final dLng = (lng2 - lng1) * 3.141592653589793 / 180;
    final lat1Rad = lat1 * 3.141592653589793 / 180;
    final lat2Rad = lat2 * 3.141592653589793 / 180;

    final y = sin(dLng) * cos(lat2Rad);
    final x = cos(lat1Rad) * sin(lat2Rad) -
        sin(lat1Rad) * cos(lat2Rad) * cos(dLng);
    final bearing = atan2(y, x) * 180 / 3.141592653589793;
    return (bearing + 360) % 360;
  }

  /// Get the best walking route - tries custom paths first, then OSRM, then Google, then fallback
  Future<WalkingRouteResult> getBestWalkingRoute({
    required double startLat,
    required double startLng,
    required double endLat,
    required double endLng,
    List<Map<String, double>>? campusWaypoints,
    String? fromLocationName,
    String? toLocationName,
    String? campusId,
  }) async {
    String? lastError;

    await _offlineStorage.initialize();
    final isOnline = await _offlineStorage.isOnline();

    if (isOnline) {
      // Try custom paths first. The backend now also resolves graph-edge routes here.
      if (fromLocationName != null && toLocationName != null) {
        final customRoute = await getCustomPathRoute(
          fromLocation: fromLocationName,
          toLocation: toLocationName,
        );

        if (customRoute.isValid) {
          debugPrint(
              'Using custom path/graph path - ${customRoute.path.length} points, ${customRoute.totalDistanceMeters}m');
          return customRoute;
        }
        lastError = customRoute.error;
      }

      // Fall back to coordinate-based graph routing when start is not a named node/path.
      if (toLocationName != null) {
        final graphRoute = await getGraphRoute(
          startLat: startLat,
          startLng: startLng,
          destinationName: toLocationName,
          campusId: campusId,
        );

        if (graphRoute.isValid) {
          debugPrint(
              'Using graph route - ${graphRoute.path.length} points, ${graphRoute.totalDistanceMeters}m');
          return graphRoute;
        }
        lastError = graphRoute.error ?? lastError;
      }
    }

    // Use the cached offline path when we have named locations.
    if (fromLocationName != null && toLocationName != null) {
      final cachedPath = await _offlineStorage.findCachedPath(
        fromLocationName,
        toLocationName,
        campus: campusId,
      );
      if (cachedPath != null && cachedPath.coordinates.isNotEmpty) {
        debugPrint(
          'Using cached offline path - ${cachedPath.coordinates.length} points',
        );
        return _buildRouteFromPath(
          path: cachedPath.coordinates,
          destinationName: toLocationName,
        );
      }
    }

    if (campusWaypoints != null && campusWaypoints.isNotEmpty) {
      final offlineRoute = calculateShortestPath(
        startLat: startLat,
        startLng: startLng,
        endLat: endLat,
        endLng: endLng,
        waypoints: campusWaypoints,
      );

      final routeWithSteps = _buildRouteFromPath(
        path: offlineRoute.path,
        destinationName: toLocationName,
      );

      if (routeWithSteps.isValid) {
        debugPrint(
          'Using offline calculated route - ${routeWithSteps.path.length} points',
        );
        return routeWithSteps;
      }
    }

    final directRoute = _buildRouteFromPath(
      path: [
        {'lat': startLat, 'lng': startLng},
        {'lat': endLat, 'lng': endLng},
      ],
      destinationName: toLocationName,
    );

    if (directRoute.isValid) {
      debugPrint('Using direct offline fallback route');
      return directRoute;
    }

    debugPrint('No saved or graph-based walking route found: $lastError');
    return WalkingRouteResult(
      path: const [],
      steps: const [],
      totalDistanceMeters: 0,
      estimatedTimeSeconds: 0,
      error: lastError ?? 'No saved route found',
    );
  }

  /// Calculate shortest path with campus waypoints
  WalkingRouteResult calculateShortestPathWithWaypoints({
    required double startLat,
    required double startLng,
    required double endLat,
    required double endLng,
    required List<Map<String, double>> waypoints,
  }) {
    return calculateShortestPath(
      startLat: startLat,
      startLng: startLng,
      endLat: endLat,
      endLng: endLng,
      waypoints: waypoints,
    );
  }

  /// Clean HTML tags from Google Maps instructions
  String _cleanHtmlTags(String html) {
    return html
        .replaceAll(RegExp(r'<[^>]*>'), '')
        .replaceAll('&nbsp;', ' ')
        .replaceAll('&', '&')
        .replaceAll('<', '<')
        .replaceAll('>', '>')
        .trim();
  }

  /// Calculate distance from current position to next waypoint
  double getDistanceToNextWaypoint(
    double currentLat,
    double currentLng,
    double waypointLat,
    double waypointLng,
  ) {
    return ShortestPathAlgorithm.calculateDistance(
      currentLat,
      currentLng,
      waypointLat,
      waypointLng,
    );
  }

  /// Find the nearest waypoint on the route from current position
  int findNearestWaypointIndex(
    double currentLat,
    double currentLng,
    List<Map<String, double>> path,
  ) {
    if (path.isEmpty) return 0;

    int nearestIndex = 0;
    double minDistance = double.infinity;

    for (int i = 0; i < path.length; i++) {
      final distance = ShortestPathAlgorithm.calculateDistance(
        currentLat,
        currentLng,
        path[i]['lat']!,
        path[i]['lng']!,
      );

      if (distance < minDistance) {
        minDistance = distance;
        nearestIndex = i;
      }
    }

    return nearestIndex;
  }

  /// Check if user has reached the destination
  bool hasReachedDestination(
    double currentLat,
    double currentLng,
    double destLat,
    double destLng, {
    double threshold = 15.0, // meters
  }) {
    final distance = ShortestPathAlgorithm.calculateDistance(
      currentLat,
      currentLng,
      destLat,
      destLng,
    );
    return distance <= threshold;
  }

  /// Check if user has gone off the route
  bool isOffRoute(
    double currentLat,
    double currentLng,
    List<Map<String, double>> path, {
    double threshold = 30.0, // meters
  }) {
    if (path.isEmpty) return false;

    // Find minimum distance to any point on the path
    double minDistance = double.infinity;
    for (var point in path) {
      final distance = ShortestPathAlgorithm.calculateDistance(
        currentLat,
        currentLng,
        point['lat']!,
        point['lng']!,
      );
      if (distance < minDistance) {
        minDistance = distance;
      }
    }

    return minDistance > threshold;
  }
}
