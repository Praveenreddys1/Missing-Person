import 'dart:convert';
import 'dart:io';
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;

void main() {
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
  String? baseUrl; // IP will be found automatically

  List<dynamic> alerts = [];
  bool isLoading = true;
  String? errorMessage;

  @override
  void initState() {
    super.initState();
    findServer();
  }

  Future<void> findServer() async {
    setState(() {
      isLoading = true;
      errorMessage = "Searching for server...";
    });

    try {
      // 1. Setup UDP socket to broadcast
      RawDatagramSocket socket = await RawDatagramSocket.bind(InternetAddress.anyIPv4, 0);
      socket.broadcastEnabled = true;
      
      // 2. Send "DISCOVER_SERVER" to the whole network (port 50001)
      socket.send(utf8.encode("DISCOVER_SERVER"), InternetAddress('255.255.255.255'), 50001);

      // 3. Listen for reply
      socket.listen((event) {
        if (event == RawSocketEvent.read) {
          final datagram = socket.receive();
          if (datagram != null) {
            String msg = utf8.decode(datagram.data);
            if (msg == "SERVER_FOUND") {
              // Server replied! We have the IP.
              setState(() {
                baseUrl = 'http://${datagram.address.address}:5000';
              });
              socket.close();
              fetchAlerts();
            }
          }
        }
      });
    } catch (e) {
      setState(() {
        errorMessage = "Discovery failed: $e";
      });
    }
  }

  Future<void> fetchAlerts() async {
    if (baseUrl == null) return; // Wait for discovery

    setState(() {
      isLoading = true;
      errorMessage = null;
    });

    try {
      final response = await http.get(Uri.parse('$baseUrl/alerts'));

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
            onPressed: () => baseUrl == null ? findServer() : fetchAlerts(),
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
                                    if (alert['phone'] != null) ...[
                                      const SizedBox(height: 16),
                                      Container(
                                        padding: const EdgeInsets.all(10),
                                        decoration: BoxDecoration(color: Colors.red[50], borderRadius: BorderRadius.circular(8)),
                                        child: Row(
                                          children: [
                                            const Icon(Icons.phone, color: Colors.red),
                                            const SizedBox(width: 10),
                                            Text('Contact: ${alert['phone']}', style: const TextStyle(color: Colors.red, fontWeight: FontWeight.bold, fontSize: 16)),
                                          ],
                                        ),
                                      )
                                    ]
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
