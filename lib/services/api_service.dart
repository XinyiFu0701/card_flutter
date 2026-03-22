import 'dart:convert';
import 'dart:io';
import 'package:http/http.dart' as http;
import 'package:erent_flutter/models/card_match.dart';

class ApiService {
  static const String _defaultBaseUrl = 'http://localhost:8000';

  static String get baseUrl {
    if (Platform.isAndroid) {
      return 'http://10.0.2.2:8000';
    }
    return _defaultBaseUrl;
  }

  static Future<List<CardMatch>> recognizeCard(String imagePath) async {
    final uri = Uri.parse('$baseUrl/api/recognize');
    final request = http.MultipartRequest('POST', uri);
    request.files.add(await http.MultipartFile.fromPath('image', imagePath));

    final streamedResponse = await request.send().timeout(
      const Duration(seconds: 30),
    );
    final response = await http.Response.fromStream(streamedResponse);

    if (response.statusCode != 200) {
      throw Exception('Recognition failed: ${response.body}');
    }

    final data = jsonDecode(response.body) as Map<String, dynamic>;
    final matches = data['matches'] as List<dynamic>? ?? [];
    return matches.map((m) => CardMatch.fromJson(m as Map<String, dynamic>)).toList();
  }

  static String getFullImageUrl(String imageUrl) {
    if (imageUrl.startsWith('http')) return imageUrl;
    return '$baseUrl$imageUrl';
  }
}
