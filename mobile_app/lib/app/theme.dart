import 'package:flutter/material.dart';

/// 3-layer design tokens mirrored with admin_panel/src/shared/styles/tokens.css.
class LudoTokens {
  static const Color primary = Color(0xFF4F46E5);
  static const Color surfaceDark = Color(0xFF0F172A);
  static const Color cardDark = Color(0xFF1E293B);
  static const Color controlledWarning = Color(0xFFD97706);

  // Colorblind-safe player palette
  static const Color red = Color(0xFFDC2626);
  static const Color green = Color(0xFF16A34A);
  static const Color yellow = Color(0xFFCA8A04);
  static const Color blue = Color(0xFF2563EB);
}

ThemeData buildLudoTheme() {
  return ThemeData(
    useMaterial3: true,
    colorScheme: ColorScheme.fromSeed(
      seedColor: LudoTokens.primary,
      brightness: Brightness.dark,
      surface: LudoTokens.surfaceDark,
    ),
    scaffoldBackgroundColor: LudoTokens.surfaceDark,
    cardTheme: CardTheme(
      color: LudoTokens.cardDark,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
    ),
    elevatedButtonTheme: ElevatedButtonThemeData(
      style: ElevatedButton.styleFrom(
        minimumSize: const Size(48, 48),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
      ),
    ),
  );
}
