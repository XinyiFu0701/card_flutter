class CardMatch {
  final int id;
  final String name;
  final String setName;
  final String number;
  final String rarity;
  final String imageUrl;
  final double price;
  final double similarity;
  bool selected;

  CardMatch({
    required this.id,
    required this.name,
    required this.setName,
    required this.number,
    required this.rarity,
    required this.imageUrl,
    required this.price,
    required this.similarity,
    this.selected = false,
  });

  factory CardMatch.fromJson(Map<String, dynamic> json) {
    final card = json['card'] as Map<String, dynamic>? ?? json;
    return CardMatch(
      id: card['id'] as int? ?? 0,
      name: card['name'] as String? ?? 'Unknown',
      setName: card['set_name'] as String? ?? '',
      number: card['number'] as String? ?? '',
      rarity: card['rarity'] as String? ?? '',
      imageUrl: card['image_url'] as String? ?? '',
      price: (card['price'] as num?)?.toDouble() ?? 0.0,
      similarity: (json['similarity'] as num?)?.toDouble() ?? 0.0,
    );
  }
}
