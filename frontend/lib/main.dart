import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:provider/provider.dart';
import 'models/models.dart';
import 'services/data_service.dart';
import 'services/api_service.dart';
import 'utils/constants.dart';
import 'screens/splash_screen.dart';
import 'accessibility_manager.dart';
import 'theme_provider.dart';
import 'locale_provider.dart';
import 'l10n/app_localizations.dart';

// Re-export LocationService for convenience
export 'services/location_service.dart';

// Data access helpers - delegate to DataService
List<Campus> get campuses => DataService.campuses;
List<Location> get allLocations => DataService.allLocations;
bool get isDataLoadedFromApi => DataService.isDataLoadedFromApi;

Future<void> loadLocationsFromApi() => DataService.loadLocationsFromApi();

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  
  final themeProvider = ThemeProvider();
  final localeProvider = LocaleProvider();

  await ApiService.initialize();
  
  await themeProvider.loadSettings();
  await localeProvider.loadSettings();
  
  runApp(
    MultiProvider(
      providers: [
        ChangeNotifierProvider.value(value: themeProvider),
        ChangeNotifierProvider.value(value: localeProvider),
      ],
      child: const UogNavigatorApp(),
    ),
  );
}

class UogNavigatorApp extends StatelessWidget {
  const UogNavigatorApp({super.key});

  static final AccessibilityManager accessibilityManager = AccessibilityManager();

  @override
  Widget build(BuildContext context) {
    return Consumer2<ThemeProvider, LocaleProvider>(
      builder: (context, themeProvider, localeProvider, _) => MaterialApp(
        title: AppConstants.appName,
        debugShowCheckedModeBanner: false,
        themeMode: themeProvider.themeMode,
        locale: localeProvider.locale,
        supportedLocales: AppLocalizations.supportedLocales,
        localizationsDelegates: const [
          AppLocalizations.delegate,
          GlobalMaterialLocalizations.delegate,
          GlobalWidgetsLocalizations.delegate,
          GlobalCupertinoLocalizations.delegate,
        ],
        theme: ThemeData(
          useMaterial3: true,
          colorScheme: ColorScheme.fromSeed(
            seedColor: AppColors.primaryColor,
            brightness: Brightness.light,
          ),
          fontFamily: 'Roboto',
        ),
        darkTheme: ThemeData(
          useMaterial3: true,
          colorScheme: ColorScheme.fromSeed(
            seedColor: AppColors.primaryColor,
            brightness: Brightness.dark,
          ),
          fontFamily: 'Roboto',
        ),
        home: SplashScreen(accessibilityManager: accessibilityManager),
      ),
    );
  }
}
