import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import 'package:geolocator/geolocator.dart';
import 'package:url_launcher/url_launcher.dart';
import '../alert/lib/screens/sighting_report_screen.dart';
import '../alert/lib/services/firebase_service.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await FirebaseService().initFirebase();
  runApp(const MissingPersonApp());
}

class MissingPersonApp extends StatelessWidget {
  const MissingPersonApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Missing Person Alerts',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: Colors.red),
        useMaterial3: true,
        appBarTheme: const AppBarTheme(
          backgroundColor: Colors.red,
          foregroundColor: Colors.white,
        ),
      ),
      home: const AlertFeedScreen(),
    );
  }
}

class AlertFeedScreen extends StatefulWidget {
  const AlertFeedScreen({super.key});

  @override
  State<AlertFeedScreen> createState() => _AlertFeedScreenState();
}

class _AlertFeedScreenState extends State<AlertFeedScreen> {
  // CONFIGURATION:
  // Use 'http://10.0.2.2:5000' for Android Emulator
  // Use your PC's IP (e.g., 'http://192.168.1.X:5000') for Real Device
  final String baseUrl = 'http://127.0.0.1:5000';

  List<dynamic> alerts = [];
  bool isLoading = true;
  String? errorMessage;
  Position? _currentPosition;

  @override
  void initState() {
    super.initState();
    _getUserLocationAndFetchAlerts();
  }

  Future<void> _getUserLocationAndFetchAlerts() async {
    bool serviceEnabled;
    LocationPermission permission;

    serviceEnabled = await Geolocator.isLocationServiceEnabled();
    if (!serviceEnabled) {
      return fetchAlerts(); // Fetch without location
    }

    permission = await Geolocator.checkPermission();
    if (permission == LocationPermission.denied) {
      permission = await Geolocator.requestPermission();
      if (permission == LocationPermission.denied) {
        return fetchAlerts();
      }
    }

    if (permission == LocationPermission.deniedForever) {
      return fetchAlerts();
    }

    try {
      Position position = await Geolocator.getCurrentPosition();
      setState(() {
        _currentPosition = position;
      });
      // Fetch nearby alerts instead of regular if we have location
      fetchAlerts(useLocation: true);
    } catch (e) {
      fetchAlerts();
    }
  }

  Future<void> fetchAlerts({bool useLocation = false}) async {
    setState(() {
      isLoading = true;
      errorMessage = null;
    });

    try {
      Uri url;
      if (useLocation && _currentPosition != null) {
        url = Uri.parse('$baseUrl/alerts/nearby?lat=${_currentPosition!.latitude}&lng=${_currentPosition!.longitude}&radius=100');
      } else {
        url = Uri.parse('$baseUrl/alerts');
      }

      final response = await http.get(url);

      if (response.statusCode == 200) {
        setState(() {
          alerts = json.decode(response.body);
          isLoading = false;
        });
      } else {
        throw Exception('Server returned ${response.statusCode}');
      }
    } catch (e) {
      setState(() {
        isLoading = false;
        errorMessage = 'Could not connect to server.\n$e';
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('🚨 Active Alerts'),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            onPressed: fetchAlerts,
          )
        ],
      ),
      body: isLoading
          ? const Center(child: CircularProgressIndicator())
          : errorMessage != null
              ? Center(child: Padding(
                  padding: const EdgeInsets.all(16.0),
                  child: Text(errorMessage!, textAlign: TextAlign.center, style: const TextStyle(color: Colors.red)),
                ))
              : alerts.isEmpty
                  ? const Center(child: Text('No active alerts found.'))
                  : ListView.builder(
                      itemCount: alerts.length,
                      itemBuilder: (context, index) {
                        final alert = alerts[index];
                        return Card(
                          margin: const EdgeInsets.all(12),
                          elevation: 4,
                          clipBehavior: Clip.antiAlias,
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              if (alert['image_file'] != null)
                                Image.network(
                                  '$baseUrl/static/uploads/${alert['image_file']}',
                                  height: 250,
                                  width: double.infinity,
                                  fit: BoxFit.cover,
                                  errorBuilder: (context, error, stackTrace) =>
                                      Container(height: 200, color: Colors.grey[200], child: const Center(child: Icon(Icons.person, size: 50))),
                                ),
                              Padding(
                                padding: const EdgeInsets.all(16.0),
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(alert['name'] ?? 'Unknown', style: const TextStyle(fontSize: 22, fontWeight: FontWeight.bold)),
                                    const SizedBox(height: 8),
                                    Text('📍 ${alert['location']}  •  ${alert['age']} years old', style: TextStyle(color: Colors.grey[700], fontWeight: FontWeight.w500)),
                                    const SizedBox(height: 12),
                                    Text(alert['description'] ?? '', style: const TextStyle(fontSize: 16)),
                                    if (alert['distance_km'] != null) ...[
                                      const SizedBox(height: 8),
                                      Container(
                                        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                                        decoration: BoxDecoration(color: Colors.orange.withOpacity(0.2), borderRadius: BorderRadius.circular(4)),
                                        child: Text('${alert['distance_km']} km away', style: const TextStyle(color: Colors.orange, fontWeight: FontWeight.bold)),
                                      ),
                                    ],
                                    if (alert['phone'] != null) ...[
                                      const SizedBox(height: 16),
                                      InkWell(
                                        onTap: () => launchUrl(Uri.parse('tel:${alert['phone']}')),
                                        child: Container(
                                          padding: const EdgeInsets.all(10),
                                          decoration: BoxDecoration(color: Colors.red[50], borderRadius: BorderRadius.circular(8)),
                                          child: Row(
                                            children: [
                                              const Icon(Icons.phone, color: Colors.red),
                                              const SizedBox(width: 10),
                                              Text('Contact: ${alert['phone']}', style: const TextStyle(color: Colors.red, fontWeight: FontWeight.bold, fontSize: 16)),
                                            ],
                                          ),
                                        ),
                                      ),
                                    ],
                                    const SizedBox(height: 16),
                                    SizedBox(
                                      width: double.infinity,
                                      child: OutlinedButton.icon(
                                        onPressed: () {
                                          Navigator.push(context, MaterialPageRoute(
                                            builder: (context) => SightingReportScreen(
                                              alertId: alert['id'],
                                              missingPersonName: alert['name'] ?? 'Unknown',
                                              baseUrl: baseUrl,
                                              currentLat: _currentPosition?.latitude,
                                              currentLng: _currentPosition?.longitude,
                                            ),
                                          ));
                                        },
                                        icon: const Icon(Icons.visibility),
                                        label: const Text('REPORT SIGHTING'),
                                        style: OutlinedButton.styleFrom(
                                          foregroundColor: Colors.red,
                                          side: const BorderSide(color: Colors.red),
                                        ),
                                      ),
                                    )
                                  ],
                                ),
                              ),
                            ],
                          ),
                        );
                      },
                    ),
    );
  }
}