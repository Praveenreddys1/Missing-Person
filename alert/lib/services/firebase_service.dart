import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';

class FirebaseService {
  final FirebaseMessaging _firebaseMessaging = FirebaseMessaging.instance;

  Future<void> initFirebase() async {
    // Determine the Firebase options based on your generated firebase_options.dart
    // For now, making sure core initializes properly if options are provided.
    // await Firebase.initializeApp(options: DefaultFirebaseOptions.currentPlatform);
    try {
      await Firebase.initializeApp();
    } catch(e) {
      print("Firebase initialization error: $e");
    }

    // Request permission for iOS/Web and newer Androids
    NotificationSettings settings = await _firebaseMessaging.requestPermission(
      alert: true,
      badge: true,
      sound: true,
    );

    print('User granted permission: ${settings.authorizationStatus}');

    // Subscribe to the global 'alerts' topic for missing person broadcasts
    try {
      await _firebaseMessaging.subscribeToTopic('alerts');
      print("Subscribed to 'alerts' topic!");
    } catch (e) {
      print("Failed to subscribe to topic: $e");
    }

    // Handle background messages via a top-level handler if needed
    // FirebaseMessaging.onBackgroundMessage(_firebaseMessagingBackgroundHandler);
  }
}

// Future<void> _firebaseMessagingBackgroundHandler(RemoteMessage message) async {
//   await Firebase.initializeApp();
//   print("Handling a background message: ${message.messageId}");
// }
