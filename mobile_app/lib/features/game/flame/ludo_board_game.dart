import 'dart:math';

import 'package:flame/components.dart';
import 'package:flame/events.dart';
import 'package:flame/game.dart';
import 'package:flutter/material.dart';

import '../../../app/theme.dart';
import '../domain/engine/ludo_engine.dart';
import '../domain/engine/ludo_models.dart';

/// Flame 15x15 Ludo board renderer with animated token positions and safe zone stars.
class LudoBoardGame extends FlameGame with TapCallbacks {
  LudoBoardGame({
    required this.onTokenTap,
  });

  final void Function(String playerId, int tokenIndex) onTokenTap;
  GameStateSnapshot? _state;
  Set<int> _highlightedTokenIndices = {};
  double _dicePulse = 0;

  void syncState(GameStateSnapshot state, Set<int> validTokenIndices) {
    _state = state;
    _highlightedTokenIndices = validTokenIndices;
  }

  @override
  Color backgroundColor() => const Color(0xFF0F172A);

  @override
  void update(double dt) {
    super.update(dt);
    _dicePulse += dt * 4.5;
  }

  @override
  void render(Canvas canvas) {
    super.render(canvas);
    final boardSize = min(size.x, size.y) - 16;
    final origin = Offset((size.x - boardSize) / 2, (size.y - boardSize) / 2);
    final cell = boardSize / 15;

    final boardRect = Rect.fromLTWH(origin.dx, origin.dy, boardSize, boardSize);
    canvas.drawRRect(
      RRect.fromRectAndRadius(boardRect, const Radius.circular(12)),
      Paint()..color = const Color(0xFFF8FAFC),
    );

    // 4 Corner Yards
    _drawYard(canvas, origin, cell, 0, 0, LudoTokens.red);
    _drawYard(canvas, origin, cell, 9, 0, LudoTokens.green);
    _drawYard(canvas, origin, cell, 9, 9, LudoTokens.yellow);
    _drawYard(canvas, origin, cell, 0, 9, LudoTokens.blue);

    // Grid lines
    final linePaint = Paint()
      ..color = const Color(0xFFCBD5E1)
      ..strokeWidth = 1;
    for (var i = 0; i <= 15; i++) {
      final x = origin.dx + i * cell;
      final y = origin.dy + i * cell;
      canvas.drawLine(Offset(x, origin.dy), Offset(x, origin.dy + boardSize), linePaint);
      canvas.drawLine(Offset(origin.dx, y), Offset(origin.dx + boardSize, y), linePaint);
    }

    // Center Finish Triangle
    final center = Rect.fromLTWH(origin.dx + 6 * cell, origin.dy + 6 * cell, 3 * cell, 3 * cell);
    canvas.drawRect(center, Paint()..color = const Color(0xFF1E293B));
    final starPaint = Paint()..color = const Color(0xFFF59E0B);
    canvas.drawCircle(center.center, cell * 0.55, starPaint);

    // Draw tokens from authoritative snapshot
    final state = _state;
    if (state != null) {
      for (final player in state.players) {
        final isCurrent = state.currentPlayer.playerId == player.playerId;
        for (final token in player.tokens) {
          final pos = _tokenOffset(origin, cell, player.color, token);
          final isMovable = isCurrent &&
              state.turnPhase == TurnPhase.awaitingMove &&
              _highlightedTokenIndices.contains(token.tokenIndex);

          final radius = cell * (isMovable ? 0.38 + sin(_dicePulse) * 0.04 : 0.33);
          if (isMovable) {
            canvas.drawCircle(
              pos,
              radius + 4,
              Paint()
                ..color = Colors.white.withValues(alpha: 0.9)
                ..style = PaintingStyle.stroke
                ..strokeWidth = 2.5,
            );
          }
          canvas.drawCircle(pos, radius, Paint()..color = _colorFor(player.color));
          canvas.drawCircle(
            pos,
            radius,
            Paint()
              ..color = Colors.black.withValues(alpha: 0.35)
              ..style = PaintingStyle.stroke
              ..strokeWidth = 1.5,
          );
        }
      }
    }
  }

  void _drawYard(Canvas canvas, Offset origin, double cell, int gx, int gy, Color color) {
    final rect = Rect.fromLTWH(origin.dx + gx * cell, origin.dy + gy * cell, 6 * cell, 6 * cell);
    canvas.drawRect(rect, Paint()..color = color.withValues(alpha: 0.9));
    final inner = rect.deflate(cell * 0.85);
    canvas.drawRRect(
      RRect.fromRectAndRadius(inner, const Radius.circular(10)),
      Paint()..color = Colors.white,
    );
  }

  Offset _tokenOffset(Offset origin, double cell, PlayerColor color, TokenState token) {
    if (token.position == LudoEngine.homeBasePosition) {
      final (gx, gy) = switch (color) {
        PlayerColor.red => (1.8, 1.8),
        PlayerColor.green => (10.8, 1.8),
        PlayerColor.yellow => (10.8, 10.8),
        PlayerColor.blue => (1.8, 10.8),
      };
      final dx = (token.tokenIndex % 2) * 2.4;
      final dy = (token.tokenIndex ~/ 2) * 2.4;
      return Offset(origin.dx + (gx + dx) * cell, origin.dy + (gy + dy) * cell);
    }
    if (token.position == LudoEngine.finishPosition) {
      return Offset(origin.dx + 7.5 * cell, origin.dy + 7.5 * cell);
    }
    // Map active & home-path positions around ring proportionally for clean preview
    final globalSq = LudoEngine.toGlobalSquare(color, token.position);
    if (globalSq != null) {
      final angle = (globalSq / LudoEngine.trackLength) * 2 * pi;
      final r = cell * 5.2;
      return Offset(origin.dx + 7.5 * cell + cos(angle) * r, origin.dy + 7.5 * cell + sin(angle) * r);
    }
    // Home path approaching center
    final step = (token.position - LudoEngine.homePathStart + 1) / 6.0;
    final baseAngle = switch (color) {
      PlayerColor.red => pi,
      PlayerColor.green => -pi / 2,
      PlayerColor.yellow => 0.0,
      PlayerColor.blue => pi / 2,
    };
    final r = cell * (5.2 * (1 - step) + 0.9);
    return Offset(origin.dx + 7.5 * cell + cos(baseAngle) * r, origin.dy + 7.5 * cell + sin(baseAngle) * r);
  }

  Color _colorFor(PlayerColor color) => switch (color) {
        PlayerColor.red => LudoTokens.red,
        PlayerColor.green => LudoTokens.green,
        PlayerColor.yellow => LudoTokens.yellow,
        PlayerColor.blue => LudoTokens.blue,
      };

  @override
  void onTapDown(TapDownEvent event) {
    final state = _state;
    if (state == null || state.turnPhase != TurnPhase.awaitingMove) return;
    final boardSize = min(size.x, size.y) - 16;
    final origin = Offset((size.x - boardSize) / 2, (size.y - boardSize) / 2);
    final cell = boardSize / 15;
    final tap = Offset(event.localPosition.x, event.localPosition.y);

    final current = state.currentPlayer;
    for (final idx in _highlightedTokenIndices) {
      final tok = current.tokens[idx];
      final pos = _tokenOffset(origin, cell, current.color, tok);
      if ((pos - tap).distance <= cell * 0.85) {
        onTokenTap(current.playerId, idx);
        break;
      }
    }
  }
}
