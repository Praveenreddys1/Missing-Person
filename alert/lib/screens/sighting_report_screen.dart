import 'dart:convert';
import 'dart:io';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:http/http.dart' as http;
import 'package:http_parser/http_parser.dart'; // Add to pubspec if missing, or use default

class SightingReportScreen extends StatefulWidget {
  final int alertId;
  final String missingPersonName;
  final String baseUrl;
  final double? currentLat;
  final double? currentLng;

  const SightingReportScreen({
    super.key,
    required this.alertId,
    required this.missingPersonName,
    required this.baseUrl,
    this.currentLat,
    this.currentLng,
  });

  @override
  State<SightingReportScreen> createState() => _SightingReportScreenState();
}

class _SightingReportScreenState extends State<SightingReportScreen> {
  final _formKey = GlobalKey<FormState>();
  String? description;
  String? exactLocation;
  String? reporterPhone;
  File? _image;
  bool _isSubmitting = false;

  final ImagePicker _picker = ImagePicker();

  Future<void> _pickImage() async {
    final XFile? pickedFile = await _picker.pickImage(source: ImageSource.camera);
    if (pickedFile != null) {
      setState(() {
        _image = File(pickedFile.path);
      });
    }
  }

  Future<void> _submitReport() async {
    if (!_formKey.currentState!.validate()) return;
    _formKey.currentState!.save();

    setState(() => _isSubmitting = true);

    try {
      var request = http.MultipartRequest('POST', Uri.parse('${widget.baseUrl}/sightings'));
      
      request.fields['alert_id'] = widget.alertId.toString();
      request.fields['description'] = description!;
      request.fields['location'] = exactLocation!;
      if (widget.currentLat != null) request.fields['lat'] = widget.currentLat.toString();
      if (widget.currentLng != null) request.fields['lng'] = widget.currentLng.toString();
      if (reporterPhone != null && reporterPhone!.isNotEmpty) {
        request.fields['reporter_phone'] = reporterPhone!;
      }

      if (_image != null) {
        request.files.add(
          await http.MultipartFile.fromPath(
            'file',
            _image!.path,
          )
        );
      }

      var response = await request.send();

      if (response.statusCode == 201) {
        if (!mounted) return;
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Sighting reported successfully! Thank you for your help.'), backgroundColor: Colors.green),
        );
        Navigator.pop(context);
      } else {
        throw Exception('Failed to report sighting');
      }
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Error: $e'), backgroundColor: Colors.red),
      );
    } finally {
      if (mounted) {
        setState(() => _isSubmitting = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Report Sighting')),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Form(
          key: _formKey,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text('Reporting for: ${widget.missingPersonName}', style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
              const SizedBox(height: 20),
              
              TextFormField(
                decoration: const InputDecoration(labelText: 'Where did you see them?', border: OutlineInputBorder()),
                validator: (val) => val == null || val.isEmpty ? 'Location is required' : null,
                onSaved: (val) => exactLocation = val,
              ),
              const SizedBox(height: 16),
              
              TextFormField(
                decoration: const InputDecoration(labelText: 'Description (clothes, direction, details)', border: OutlineInputBorder()),
                maxLines: 3,
                validator: (val) => val == null || val.isEmpty ? 'Description is required' : null,
                onSaved: (val) => description = val,
              ),
              const SizedBox(height: 16),
              
              TextFormField(
                decoration: const InputDecoration(labelText: 'Your Phone Number (Optional)', border: OutlineInputBorder()),
                keyboardType: TextInputType.phone,
                onSaved: (val) => reporterPhone = val,
              ),
              const SizedBox(height: 20),
              
              _image == null
                  ? OutlinedButton.icon(
                      onPressed: _pickImage,
                      icon: const Icon(Icons.camera_alt),
                      label: const Text('Take Photo (Optional)'),
                    )
                  : Column(
                      children: [
                        Image.file(_image!, height: 150),
                        TextButton(onPressed: _pickImage, child: const Text('Retake Photo'))
                      ],
                    ),
              
              const SizedBox(height: 30),
              
              ElevatedButton(
                onPressed: _isSubmitting ? null : _submitReport,
                style: ElevatedButton.styleFrom(backgroundColor: Colors.red, padding: const EdgeInsets.all(16)),
                child: _isSubmitting 
                    ? const CircularProgressIndicator(color: Colors.white)
                    : const Text('SUBMIT REPORT', style: TextStyle(color: Colors.white, fontSize: 16, fontWeight: FontWeight.bold)),
              )
            ],
          ),
        ),
      ),
    );
  }
}
