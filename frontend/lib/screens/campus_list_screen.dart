import 'package:flutter/material.dart';
import 'package:geolocator/geolocator.dart';
import 'package:url_launcher/url_launcher.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'dart:math';
import '../models/models.dart';
import '../services/api_service.dart';
import '../services/location_service.dart';
import '../services/data_service.dart';
import '../accessibility_manager.dart';
import '../voice_navigation_service.dart';
import '../draggable_widget.dart';
import '../l10n/app_localizations.dart';
import 'campus_detail_screen.dart';
import 'campus_map_screen.dart';
import 'settings_screen.dart';
import 'ai_chat_screen.dart';

/// Campus List Screen - Shows all campuses
class CampusListScreen extends StatefulWidget {
  final Position? currentPosition;
  final AccessibilityManager accessibilityManager;

  const CampusListScreen({
    super.key,
    this.currentPosition,
    required this.accessibilityManager,
  });

  @override
  State<CampusListScreen> createState() => _CampusListScreenState();
}

class _CampusListScreenState extends State<CampusListScreen> {
  Position? _position;
  bool _isLoadingLocation = false;
  String? _locationError;
  String? _pendingFriendUsername;
  String? _currentLocationName;

  String? _findNearestLocationName(double lat, double lng) {
    double minDistance = double.infinity;
    Location? nearestLocation;

    for (final location in DataService.allLocations) {
      final distance = _calculateDistance(lat, lng, location.lat, location.lng);
      if (distance < minDistance) {
        minDistance = distance;
        nearestLocation = location;
      }
    }

    if (nearestLocation != null && minDistance <= 0.05) {
      // Within ~50 meters
      return nearestLocation.name;
    }
    return null;
  }

  double _calculateDistance(
      double lat1, double lng1, double lat2, double lng2) {
    // Simple distance calculation (approximate)
    const double earthRadius = 6371; // km
    final dLat = _toRadians(lat2 - lat1);
    final dLng = _toRadians(lng2 - lng1);
    final a = sin(dLat / 2) * sin(dLat / 2) +
        cos(_toRadians(lat1)) *
            cos(_toRadians(lat2)) *
            sin(dLng / 2) *
            sin(dLng / 2);
    final c = 2 * atan2(sqrt(a), sqrt(1 - a));
    return earthRadius * c;
  }

  double _toRadians(double degree) {
    return degree * pi / 180;
  }

  @override
  void initState() {
    super.initState();
    _updatePosition(widget.currentPosition);
    if (_position == null) {
      _getCurrentLocation();
    }
    _startLocationRequestPolling();
  }

  void _updatePosition(Position? position) {
    setState(() {
      _position = position;
      if (position != null) {
        _currentLocationName =
            _findNearestLocationName(position.latitude, position.longitude);
      } else {
        _currentLocationName = null;
      }
    });

    // Announce location change to TalkBack
    if (position != null && _currentLocationName != null) {
      widget.accessibilityManager.announceToTalkBack(
          context, 'Current location: $_currentLocationName');
    }
  }

  void _startLocationRequestPolling() {
    Future.doWhile(() async {
      await Future.delayed(const Duration(seconds: 2));
      if (mounted) {
        await _checkLocationRequest();
      }
      return mounted;
    });
  }

  Future<void> _checkLocationRequest() async {
    final userId = await _getTelegramUserId();
    if (userId == null) return;

    try {
      final response = await ApiService.checkLocationRequest(userId);
      if (response != null && response['requested'] == true) {
        if (_pendingFriendUsername == null) {
          _pendingFriendUsername = 'pending';
          await _respondToLocationRequest(userId);
        }
      }
    } catch (e) {
      // Ignore polling errors
    }
  }

  Future<String?> _getTelegramUserId() async {
    return 'app_user';
  }

  Future<void> _respondToLocationRequest(String userId) async {
    Position? position = _position;
    if (position == null) {
      // Import location share service dynamically
      position = await _getCurrentLocationFromService();
    }

    if (position != null) {
      final coords = '${position.latitude},${position.longitude}';
      final result = await ApiService.submitLocation(
        userId: userId,
        coords: coords,
        locationName: 'My Current Location',
      );

      if (result != null && result['success'] == true) {
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(
              content: Text('✅ Location shared: $coords'),
              backgroundColor: Colors.green,
            ),
          );
        }
      } else {
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(
              content: Text('❌ Failed: ${result?['error'] ?? 'Unknown error'}'),
              backgroundColor: Colors.red,
            ),
          );
        }
      }
    } else {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('❌ Could not get GPS location'),
            backgroundColor: Colors.red,
          ),
        );
      }
    }

    _pendingFriendUsername = null;
  }

  Future<Position?> _getCurrentLocationFromService() async {
    try {
      bool serviceEnabled = await Geolocator.isLocationServiceEnabled();
      if (!serviceEnabled) return null;

      LocationPermission permission = await Geolocator.checkPermission();
      if (permission == LocationPermission.denied) {
        permission = await Geolocator.requestPermission();
      }

      if (permission == LocationPermission.denied ||
          permission == LocationPermission.deniedForever) {
        return null;
      }

      return await Geolocator.getCurrentPosition(
        desiredAccuracy: LocationAccuracy.high,
      );
    } catch (e) {
      return null;
    }
  }

  Future<void> _getCurrentLocation() async {
    setState(() {
      _isLoadingLocation = true;
      _locationError = null;
    });

    final position = await LocationService.getCurrentLocation();
    setState(() {
      _isLoadingLocation = false;
      if (position != null) {
        _updatePosition(position);
        _updateServerLocation('${position.latitude},${position.longitude}');
      } else {
        _locationError = 'Could not get location';
      }
    });
  }

  void _showAccessibilityDialog(BuildContext context) {
    final accessibilityManager = widget.accessibilityManager;

    showDialog(
      context: context,
      builder: (context) => AlertDialog(
        title: const Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.accessibility_new, color: Color(0xFF1E88E5)),
            SizedBox(width: 8),
            Flexible(
              child: Text(
                'Accessibility Settings',
                overflow: TextOverflow.ellipsis,
              ),
            ),
          ],
        ),
        content: StatefulBuilder(
          builder: (context, setState) => Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              SwitchListTile(
                title: const Text('Blind Mode'),
                subtitle: const Text('Enable voice guidance and gestures'),
                value: accessibilityManager.isBlindMode,
                onChanged: (value) {
                  setState(() {
                    if (value) {
                      accessibilityManager.enableBlindMode();
                      accessibilityManager.voiceService
                          .speak('Blind mode enabled');
                    } else {
                      accessibilityManager.disableBlindMode();
                    }
                  });
                },
              ),
              const Divider(),
              const ListTile(
                leading: Icon(Icons.touch_app),
                title: Text('Gestures'),
                subtitle: Text(
                  '• Double click: Voice command\n'
                  '• Triple click: Emergency\n'
                  '• Swipe up: Next instruction\n'
                  '• Swipe down: Pause navigation',
                ),
              ),
              const Divider(),
              ElevatedButton.icon(
                onPressed: () {
                  accessibilityManager.detectBlindUser();
                  Navigator.pop(context);
                  ScaffoldMessenger.of(context).showSnackBar(
                    const SnackBar(
                      content: Text('Analyzing... Please look at the camera'),
                      duration: Duration(seconds: 3),
                    ),
                  );
                },
                icon: const Icon(Icons.camera_alt),
                label: const Text('Detect Blind User'),
                style: ElevatedButton.styleFrom(
                  backgroundColor: const Color(0xFF1E88E5),
                  foregroundColor: Colors.white,
                ),
              ),
            ],
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Close'),
          ),
        ],
      ),
    );
  }

  Future<void> _updateServerLocation(String coords) async {
    final userId = 'app_user';
    try {
      final prefs = await SharedPreferences.getInstance();
      final telegramUsername = prefs.getString('telegram_user_id') ?? '';
      await ApiService.updateLocation(
        userId: userId,
        coords: coords,
        telegramUsername: telegramUsername.isNotEmpty ? telegramUsername : null,
      );
    } catch (e) {
      // Silently fail
    }
  }

  void _shareCurrentLocation() async {
    final telegramController = TextEditingController();
    final emailController = TextEditingController();
    String shareMethod = 'telegram';

    showDialog(
      context: context,
      builder: (context) => StatefulBuilder(
        builder: (context, setState) => AlertDialog(
          title: const Text('Share My Location'),
          content: SizedBox(
            width: double.maxFinite,
            child: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Share your current GPS location with a friend.',
                    style: TextStyle(color: Colors.grey[600]),
                  ),
                  const SizedBox(height: 16),
                  // Toggle between Telegram and Email
                  Row(
                    children: [
                      Expanded(
                        child: Radio<String>(
                          value: 'telegram',
                          groupValue: shareMethod,
                          onChanged: (value) {
                            setState(() {
                              shareMethod = value!;
                            });
                          },
                        ),
                      ),
                      const Text('Telegram'),
                      const SizedBox(width: 16),
                      Expanded(
                        child: Radio<String>(
                          value: 'email',
                          groupValue: shareMethod,
                          onChanged: (value) {
                            setState(() {
                              shareMethod = value!;
                            });
                          },
                        ),
                      ),
                      const Text('Email'),
                    ],
                  ),
                  const SizedBox(height: 16),
                  if (shareMethod == 'telegram') ...[
                    TextField(
                      controller: telegramController,
                      decoration: InputDecoration(
                        labelText: 'Telegram Username',
                        hintText: 'Enter username (e.g., john_doe)',
                        prefixText: '@',
                        border: OutlineInputBorder(
                          borderRadius: BorderRadius.circular(8),
                        ),
                        prefixIcon: const Icon(Icons.telegram),
                        isDense: true,
                      ),
                      keyboardType: TextInputType.text,
                      textInputAction: TextInputAction.done,
                      onSubmitted: (value) {
                        _sendCurrentLocation(context, 'telegram',
                            telegramController.text.trim(), '');
                      },
                    ),
                    const SizedBox(height: 8),
                    Text(
                      'Your friend must have started the Telegram bot.',
                      style: TextStyle(fontSize: 12, color: Colors.grey[500]),
                    ),
                  ] else ...[
                    TextField(
                      controller: emailController,
                      decoration: InputDecoration(
                        labelText: 'Email Address',
                        hintText: 'Enter email (e.g., john@example.com)',
                        border: OutlineInputBorder(
                          borderRadius: BorderRadius.circular(8),
                        ),
                        prefixIcon: const Icon(Icons.email),
                        isDense: true,
                      ),
                      keyboardType: TextInputType.emailAddress,
                      textInputAction: TextInputAction.done,
                      onSubmitted: (value) {
                        _sendCurrentLocation(
                            context, 'email', '', emailController.text.trim());
                      },
                    ),
                    const SizedBox(height: 8),
                    Text(
                      'A Google Maps link will be sent to the email.',
                      style: TextStyle(fontSize: 12, color: Colors.grey[500]),
                    ),
                  ],
                ],
              ),
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context),
              child: const Text('Cancel'),
            ),
            ElevatedButton.icon(
              onPressed: () {
                if (shareMethod == 'telegram') {
                  _sendCurrentLocation(
                      context, 'telegram', telegramController.text.trim(), '');
                } else {
                  _sendCurrentLocation(
                      context, 'email', '', emailController.text.trim());
                }
              },
              icon: Icon(shareMethod == 'telegram' ? Icons.send : Icons.email),
              label: Text(shareMethod == 'telegram' ? 'Share' : 'Send Email'),
              style: ElevatedButton.styleFrom(
                backgroundColor: shareMethod == 'telegram'
                    ? const Color(0xFF0088CC)
                    : Colors.red,
                foregroundColor: Colors.white,
              ),
            ),
          ],
        ),
      ),
    );
  }

  void _shareCurrentLocationViaEmail() async {
    final emailController = TextEditingController();

    showDialog(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Share via Email'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Share your current GPS location via email.',
              style: TextStyle(color: Colors.grey[600]),
            ),
            const SizedBox(height: 16),
            TextField(
              controller: emailController,
              decoration: InputDecoration(
                labelText: 'Email Address',
                hintText: 'Enter email (e.g., john@example.com)',
                border: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(8),
                ),
                prefixIcon: const Icon(Icons.email),
                isDense: true,
              ),
              keyboardType: TextInputType.emailAddress,
              textInputAction: TextInputAction.done,
              onSubmitted: (value) {
                _sendCurrentLocation(
                    context, 'email', '', emailController.text.trim());
              },
            ),
            const SizedBox(height: 8),
            Text(
              'A Google Maps link will be sent to the email.',
              style: TextStyle(fontSize: 12, color: Colors.grey[500]),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Cancel'),
          ),
          ElevatedButton.icon(
            onPressed: () {
              _sendCurrentLocation(
                  context, 'email', '', emailController.text.trim());
            },
            icon: const Icon(Icons.email),
            label: const Text('Send Email'),
            style: ElevatedButton.styleFrom(
              backgroundColor: Colors.red,
              foregroundColor: Colors.white,
            ),
          ),
        ],
      ),
    );
  }

  void _sendCurrentLocation(BuildContext dialogContext, String shareMethod,
      String friendUsername, String recipientEmail) async {
    // Validate input based on share method
    if (shareMethod == 'telegram' && friendUsername.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Please enter a friend\'s username'),
          backgroundColor: Colors.red,
        ),
      );
      return;
    }

    if (shareMethod == 'email' && recipientEmail.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Please enter an email address'),
          backgroundColor: Colors.red,
        ),
      );
      return;
    }

    // Clean Telegram username if needed
    String? cleanUsername;
    if (shareMethod == 'telegram') {
      cleanUsername = friendUsername.startsWith('@')
          ? friendUsername.substring(1)
          : friendUsername;
    }

    Navigator.pop(dialogContext);

    showDialog(
      context: context,
      barrierDismissible: false,
      builder: (context) => const Center(child: CircularProgressIndicator()),
    );

    try {
      Position? position = _position;
      if (position == null) {
        position = await _getCurrentLocationFromService();
      }

      if (position == null) {
        if (context.mounted) Navigator.pop(context);
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('❌ Could not get your location. Please enable GPS.'),
            backgroundColor: Colors.red,
          ),
        );
        return;
      }

      final coords = '${position.latitude},${position.longitude}';

      if (shareMethod == 'telegram') {
        // Share via Telegram
        final result = await ApiService.shareLocationToFriend(
          senderId: 'app_user',
          friendUsername: cleanUsername!,
          coords: coords,
          locationName: 'My Current Location',
          senderName: 'UOG Navigator User',
        );

        if (context.mounted) {
          Navigator.pop(context);

          if (result != null && result['success'] == true) {
            ScaffoldMessenger.of(context).showSnackBar(
              SnackBar(
                content: Text('✅ Location sent to @$cleanUsername!'),
                backgroundColor: Colors.green,
              ),
            );
          } else {
            ScaffoldMessenger.of(context).showSnackBar(
              SnackBar(
                content:
                    Text('❌ Failed: ${result?['error'] ?? 'Unknown error'}'),
                backgroundColor: Colors.red,
              ),
            );
          }
        }
      } else {
        // Share via Email
        final result = await ApiService.shareLocationViaEmail(
          senderId: 'app_user',
          recipientEmail: recipientEmail,
          coords: coords,
          locationName: 'My Current Location',
          senderName: 'UOG Navigator User',
        );

        if (context.mounted) {
          Navigator.pop(context);

          if (result != null && result['success'] == true) {
            ScaffoldMessenger.of(context).showSnackBar(
              SnackBar(
                content: Text('✅ Location sent to $recipientEmail!'),
                backgroundColor: Colors.green,
              ),
            );
          } else {
            ScaffoldMessenger.of(context).showSnackBar(
              SnackBar(
                content:
                    Text('❌ Failed: ${result?['error'] ?? 'Unknown error'}'),
                backgroundColor: Colors.red,
              ),
            );
          }
        }
      }
    } catch (e) {
      if (context.mounted) {
        Navigator.pop(context);
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('❌ Error: $e'),
            backgroundColor: Colors.red,
          ),
        );
      }
    }
  }

  Future<void> _openTelegramBot() async {
    const botUsername = 'UOGStudentNavBot';
    const telegramPackage = 'org.telegram.messenger';

    bool success = false;

    // Method 1: Try Telegram app with direct link
    try {
      final Uri telgUrl = Uri.parse('tg://resolve?domain=$botUsername');
      await launchUrl(telgUrl, mode: LaunchMode.externalApplication);
      success = true;
    } catch (e) {}

    // Method 2: Try with package name via intent
    if (!success) {
      try {
        final Uri intentUrl = Uri.parse(
            'intent://t.me/$botUsername#Intent;scheme=https;package=$telegramPackage;end');
        await launchUrl(intentUrl, mode: LaunchMode.externalApplication);
        success = true;
      } catch (e) {}
    }

    // Method 3: Open web URL in external browser
    if (!success) {
      try {
        final Uri webUrl = Uri.parse('https://t.me/$botUsername');
        await launchUrl(webUrl, mode: LaunchMode.externalApplication);
        success = true;
      } catch (e) {}
    }

    // Method 4: Try in-app webview
    if (!success) {
      try {
        final Uri webUrl = Uri.parse('https://t.me/$botUsername');
        await launchUrl(webUrl, mode: LaunchMode.inAppWebView);
        success = true;
      } catch (e) {}
    }

    if (!success && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Could not open. Search @UOGStudentNavBot in Telegram'),
          backgroundColor: Colors.red,
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onDoubleTap: _handleScreenDoubleTap,
      child: Scaffold(
        body: CustomScrollView(
          slivers: [
            SliverAppBar(
              expandedHeight: 180,
              floating: false,
              pinned: true,
              backgroundColor: const Color(0xFF1E88E5),
              foregroundColor: Colors.white,
              actions: [
                IconButton(
                  icon: const Icon(Icons.my_location),
                  onPressed: () async {
                    ScaffoldMessenger.of(context).showSnackBar(
                      SnackBar(
                        content: const Text('📍 Getting your location...'),
                        duration: const Duration(seconds: 3),
                      ),
                    );
                    final position = await _getCurrentLocationFromService();
                    if (position != null) {
                      _updatePosition(position);
                      _updateServerLocation(
                          '${position.latitude},${position.longitude}');
                      ScaffoldMessenger.of(context).showSnackBar(
                        SnackBar(
                          content: Text(
                              '✅ Location saved! Lat: ${position.latitude.toStringAsFixed(6)}, Lng: ${position.longitude.toStringAsFixed(6)}'),
                          backgroundColor: Colors.green,
                        ),
                      );
                    }
                  },
                  tooltip: 'Get My Location',
                ),
                Semantics(
                  label: 'Share my location via Telegram',
                  button: true,
                  child: IconButton(
                    icon: const Icon(Icons.share_location),
                    onPressed: _shareCurrentLocation,
                    tooltip: 'Share My Location via Telegram',
                  ),
                ),
                PopupMenuButton<String>(
                  icon: const Icon(Icons.more_vert),
                  onSelected: (value) {
                    switch (value) {
                      case 'settings':
                        Navigator.push(
                          context,
                          MaterialPageRoute(
                            builder: (_) => SettingsScreen(
                              accessibilityManager: widget.accessibilityManager,
                            ),
                          ),
                        );
                        break;
                      case 'accessibility':
                        _showAccessibilityDialog(context);
                        break;
                    }
                  },
                  itemBuilder: (context) => [
                    const PopupMenuItem(
                      value: 'settings',
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          const Icon(Icons.settings),
                          const SizedBox(width: 12),
                          const Flexible(
                            child: Text(
                              'Settings',
                              overflow: TextOverflow.ellipsis,
                            ),
                          ),
                        ],
                      ),
                    ),
                    const PopupMenuItem(
                      value: 'accessibility',
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          const Icon(Icons.accessibility_new),
                          const SizedBox(width: 12),
                          const Flexible(
                            child: Text(
                              'Accessibility',
                              overflow: TextOverflow.ellipsis,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ],
              flexibleSpace: FlexibleSpaceBar(
                title: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      AppLocalizations.of(context)?.selectCampus ??
                          'Select Campus',
                      style: const TextStyle(fontWeight: FontWeight.bold),
                    ),
                    if (_currentLocationName != null)
                      Text(
                        'Near: $_currentLocationName',
                        style: const TextStyle(
                            fontSize: 12, fontWeight: FontWeight.normal),
                      ),
                  ],
                ),
                centerTitle: false,
                background: Container(
                  decoration: const BoxDecoration(
                    gradient: LinearGradient(
                      begin: Alignment.topLeft,
                      end: Alignment.bottomRight,
                      colors: [
                        Color(0xFF1E88E5),
                        Color(0xFF1565C0),
                        Color(0xFF0D47A1),
                      ],
                    ),
                  ),
                  child: Stack(
                    children: [
                      Positioned(
                        right: -30,
                        top: 30,
                        child: Icon(
                          Icons.school,
                          size: 150,
                          color: Colors.white.withOpacity(0.1),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
            if (_locationError != null)
              SliverToBoxAdapter(
                child: Container(
                  margin: const EdgeInsets.all(16),
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: Colors.red.withOpacity(0.1),
                    borderRadius: BorderRadius.circular(8),
                    border: Border.all(color: Colors.red.withOpacity(0.3)),
                  ),
                  child: Row(
                    children: [
                      const Icon(Icons.warning, color: Colors.red, size: 20),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(_locationError!,
                            style: const TextStyle(color: Colors.red)),
                      ),
                      TextButton(
                        onPressed: _getCurrentLocation,
                        child: const Text('Retry'),
                      ),
                    ],
                  ),
                ),
              ),
            SliverPadding(
              padding: const EdgeInsets.all(16),
              sliver: DataService.campuses.isEmpty
                  ? SliverFillRemaining(
                      hasScrollBody: false,
                      child: Center(
                        child: Padding(
                          padding: const EdgeInsets.all(24),
                          child: Column(
                            mainAxisAlignment: MainAxisAlignment.center,
                            children: [
                              const Icon(
                                Icons.location_city_outlined,
                                size: 64,
                                color: Colors.grey,
                              ),
                              const SizedBox(height: 16),
                              const Text(
                                'No campuses available yet.',
                                textAlign: TextAlign.center,
                                style: TextStyle(
                                  fontSize: 18,
                                  fontWeight: FontWeight.w600,
                                ),
                              ),
                              const SizedBox(height: 8),
                              Text(
                                'Add campuses from the admin panel and they will appear here.',
                                textAlign: TextAlign.center,
                                style: TextStyle(
                                  color: Colors.grey[600],
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    )
                  : SliverList(
                      delegate: SliverChildBuilderDelegate(
                        (context, index) {
                          final campus = DataService.campuses[index];
                          return _buildCampusCard(context, campus);
                        },
                        childCount: DataService.campuses.length,
                      ),
                    ),
            ),
          ],
        ),
        floatingActionButton: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            DraggableFAB(
              icon: Icons.smart_toy_outlined,
              label: 'AI Assistant',
              backgroundColor: const Color(0xFF6750A4),
              foregroundColor: Colors.white,
              onPressed: () {
                Navigator.push(
                  context,
                  MaterialPageRoute(builder: (_) => const AIChatScreen()),
                );
              },
              initialX: 20,
              initialY: 120,
            ),
          ],
        ),
      ),
    );
  }

  void _handleScreenDoubleTap() {
    widget.accessibilityManager.enableBlindMode();
    VoiceNavigationService().initialize().then((_) {
      VoiceNavigationService().startVoiceNavigation(context);
    });
  }

  Widget _buildCampusCard(BuildContext context, Campus campus) {
    final locationCount =
        DataService.allLocations.where((l) => l.campus == campus.id).length;
    final categoryCount = DataService.allLocations
        .where((l) => l.campus == campus.id)
        .map((l) => l.category)
        .toSet()
        .length;

    String distanceText = '';
    if (_position != null) {
      final distance = LocationService.calculateDistance(
        _position!.latitude,
        _position!.longitude,
        campus.lat,
        campus.lng,
      );
      distanceText = LocationService.formatDistance(distance);
    }

    return Semantics(
      label: '${campus.name} campus, ${campus.description}',
      hint: 'Double tap to open ${campus.name} map',
      button: true,
      child: Container(
        margin: const EdgeInsets.only(bottom: 16),
        decoration: BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
            colors: [
              campus.color,
              campus.color.withOpacity(0.7),
            ],
          ),
          borderRadius: BorderRadius.circular(20),
          boxShadow: [
            BoxShadow(
              color: campus.color.withOpacity(0.4),
              blurRadius: 15,
              offset: const Offset(0, 8),
            ),
          ],
        ),
        child: Stack(
          children: [
            Positioned(
              right: -20,
              bottom: -20,
              child: Icon(
                campus.icon,
                size: 120,
                color: Colors.white.withOpacity(0.15),
              ),
            ),
            Padding(
              padding: const EdgeInsets.all(24),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Container(
                        padding: const EdgeInsets.all(12),
                        decoration: BoxDecoration(
                          color: Colors.white.withOpacity(0.2),
                          borderRadius: BorderRadius.circular(12),
                        ),
                        child: Icon(campus.icon, color: Colors.white, size: 32),
                      ),
                      const Spacer(),
                    ],
                  ),
                  const SizedBox(height: 20),
                  Text(
                    campus.name,
                    style: const TextStyle(
                      color: Colors.white,
                      fontSize: 24,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                  const SizedBox(height: 8),
                  Text(
                    campus.description,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(
                      color: Colors.white.withOpacity(0.9),
                      fontSize: 14,
                    ),
                  ),
                  const SizedBox(height: 16),
                  Row(
                    children: [
                      Flexible(
                        child: _buildInfoChip(
                            Icons.location_on, '$locationCount Places'),
                      ),
                      const SizedBox(width: 8),
                      Flexible(
                        child: _buildInfoChip(
                            Icons.category, '$categoryCount Categories'),
                      ),
                      if (distanceText.isNotEmpty) ...[
                        const SizedBox(width: 8),
                        Flexible(
                          child: _buildInfoChip(
                              Icons.directions_walk, distanceText),
                        ),
                      ],
                    ],
                  ),
                  const SizedBox(height: 20),
                  Row(
                    children: [
                      Expanded(
                        child: ElevatedButton.icon(
                          onPressed: () {
                            Navigator.push(
                              context,
                              MaterialPageRoute(
                                builder: (context) => CampusMapScreen(
                                  campus: campus,
                                  currentPosition: _position,
                                ),
                              ),
                            );
                          },
                          icon: const Icon(Icons.map, size: 18),
                          label: Text(AppLocalizations.of(context)?.viewMap ??
                              'View Map'),
                          style: ElevatedButton.styleFrom(
                            backgroundColor: Colors.white,
                            foregroundColor: campus.color,
                            padding: const EdgeInsets.symmetric(vertical: 12),
                            shape: RoundedRectangleBorder(
                              borderRadius: BorderRadius.circular(12),
                            ),
                          ),
                        ),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: OutlinedButton.icon(
                          onPressed: () {
                            Navigator.push(
                              context,
                              MaterialPageRoute(
                                builder: (context) => CampusDetailPage(
                                  campus: campus,
                                  currentPosition: _position,
                                ),
                              ),
                            );
                          },
                          icon: const Icon(Icons.list, size: 18),
                          label: const Text('Details'),
                          style: OutlinedButton.styleFrom(
                            foregroundColor: Colors.white,
                            side: const BorderSide(color: Colors.white),
                            padding: const EdgeInsets.symmetric(vertical: 12),
                            shape: RoundedRectangleBorder(
                              borderRadius: BorderRadius.circular(12),
                            ),
                          ),
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildInfoChip(IconData icon, String text) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 3),
      decoration: BoxDecoration(
        color: Colors.white.withOpacity(0.2),
        borderRadius: BorderRadius.circular(20),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 12, color: Colors.white),
          const SizedBox(width: 3),
          ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 60),
            child: Text(
              text,
              style: const TextStyle(color: Colors.white, fontSize: 10),
              overflow: TextOverflow.ellipsis,
            ),
          ),
        ],
      ),
    );
  }
}
