import 'package:go_router/go_router.dart';

import '../features/game/presentation/game_board_screen.dart';
import '../features/screens/all_screens.dart';

final ludoRouter = GoRouter(
  initialLocation: '/splash',
  routes: [
    GoRoute(path: '/splash', builder: (_, __) => const SplashScreen()),
    GoRoute(path: '/auth', builder: (_, __) => const AuthScreen()),
    GoRoute(path: '/home', builder: (_, __) => const HomeScreen()),
    GoRoute(path: '/profile', builder: (_, __) => const ProfileScreen()),
    GoRoute(path: '/modes', builder: (_, __) => const GameModeSelectionScreen()),
    GoRoute(path: '/create-room', builder: (_, __) => const CreateRoomScreen()),
    GoRoute(path: '/join-room', builder: (_, __) => const JoinRoomScreen()),
    GoRoute(
      path: '/lobby/:code',
      builder: (_, state) => MultiplayerLobbyScreen(
        roomCode: state.pathParameters['code'] ?? 'ROOM',
        isControlled: state.uri.queryParameters['controlled'] == 'true',
      ),
    ),
    GoRoute(
      path: '/game',
      builder: (_, state) => GameBoardScreen(
        mode: state.uri.queryParameters['mode'] ?? 'local',
        isControlled: state.uri.queryParameters['controlled'] == 'true',
      ),
    ),
    GoRoute(path: '/results', builder: (_, __) => const GameResultsScreen()),
    GoRoute(path: '/history', builder: (_, __) => const MatchHistoryScreen()),
    GoRoute(path: '/settings', builder: (_, __) => const SettingsScreen()),
  ],
);
