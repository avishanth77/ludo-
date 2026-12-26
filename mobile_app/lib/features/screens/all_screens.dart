import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../app/theme.dart';

/// Screen 1: Splash Screen
class SplashScreen extends StatefulWidget {
  const SplashScreen({super.key});

  @override
  State<SplashScreen> createState() => _SplashScreenState();
}

class _SplashScreenState extends State<SplashScreen> {
  @override
  void initState() {
    super.initState();
    Future.delayed(const Duration(milliseconds: 900), () {
      if (mounted) context.go('/home');
    });
  }

  @override
  Widget build(BuildContext context) {
    return const Scaffold(
      body: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.casino, size: 72, color: LudoTokens.primary),
            SizedBox(height: 16),
            Text('LODU ARENA', style: TextStyle(fontSize: 28, fontWeight: FontWeight.bold)),
            SizedBox(height: 8),
            Text('Fair Play & Controlled Testing Modes', style: TextStyle(color: Colors.white60)),
          ],
        ),
      ),
    );
  }
}

/// Screen 2: Login & Registration
class AuthScreen extends StatelessWidget {
  const AuthScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return DefaultTabController(
      length: 2,
      child: Scaffold(
        appBar: AppBar(
          title: const Text('Account'),
          bottom: const TabBar(tabs: [Tab(text: 'Login'), Tab(text: 'Register')]),
        ),
        body: TabBarView(
          children: [
            _AuthForm(isRegister: false, onSubmit: () => context.go('/home')),
            _AuthForm(isRegister: true, onSubmit: () => context.go('/home')),
          ],
        ),
      ),
    );
  }
}

class _AuthForm extends StatelessWidget {
  const _AuthForm({required this.isRegister, required this.onSubmit});
  final bool isRegister;
  final VoidCallback onSubmit;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        children: [
          if (isRegister) ...[
            const TextField(decoration: InputDecoration(labelText: 'Username')),
            const SizedBox(height: 12),
          ],
          const TextField(decoration: InputDecoration(labelText: 'Email')),
          const SizedBox(height: 12),
          const TextField(decoration: InputDecoration(labelText: 'Password'), obscureText: true),
          const SizedBox(height: 24),
          SizedBox(
            width: double.infinity,
            child: ElevatedButton(
              onPressed: onSubmit,
              child: Text(isRegister ? 'Create Account' : 'Sign In'),
            ),
          ),
        ],
      ),
    );
  }
}

/// Screen 3: Home Screen
class HomeScreen extends StatelessWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('LODU Arena'),
        actions: [
          IconButton(icon: const Icon(Icons.person), onPressed: () => context.push('/profile')),
          IconButton(icon: const Icon(Icons.settings), onPressed: () => context.push('/settings')),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.all(20),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text('Ready to roll?', style: TextStyle(fontSize: 22, fontWeight: FontWeight.bold)),
                  const SizedBox(height: 8),
                  const Text('Choose Fair Play, Local, AI, Private, or a clearly labeled Controlled Room.'),
                  const SizedBox(height: 16),
                  ElevatedButton.icon(
                    onPressed: () => context.push('/modes'),
                    icon: const Icon(Icons.play_arrow),
                    label: const Text('Play Now'),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),
          Row(
            children: [
              Expanded(
                child: ElevatedButton(
                  onPressed: () => context.push('/create-room'),
                  child: const Text('Create Room'),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: OutlinedButton(
                  onPressed: () => context.push('/join-room'),
                  child: const Text('Join by Code'),
                ),
              ),
            ],
          ),
          const SizedBox(height: 16),
          ListTile(
            leading: const Icon(Icons.history),
            title: const Text('Match History'),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.push('/history'),
          ),
          ListTile(
            leading: const Icon(Icons.login),
            title: const Text('Sign In / Register'),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.push('/auth'),
          ),
        ],
      ),
    );
  }
}

/// Screen 4: Player Profile
class ProfileScreen extends StatelessWidget {
  const ProfileScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Player Profile')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: const [
          ListTile(leading: CircleAvatar(child: Icon(Icons.person)), title: Text('Guest Player'), subtitle: Text('Fair Play Rating: 1000')),
          Card(child: ListTile(title: Text('Total Games'), trailing: Text('0'))),
          Card(child: ListTile(title: Text('Wins'), trailing: Text('0'))),
          Card(child: ListTile(title: Text('Captures'), trailing: Text('0'))),
        ],
      ),
    );
  }
}

/// Screen 5: Game Mode Selection (5 Modes)
class GameModeSelectionScreen extends StatelessWidget {
  const GameModeSelectionScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final modes = [
      ('Local Multiplayer', 'Pass & play 2–4 players on one device', '/game?mode=local', Icons.group),
      ('Play vs Computer', 'Challenge AI bots locally', '/game?mode=vs_computer', Icons.smart_toy),
      ('Online Fair Play', 'Authoritative CSPRNG multiplayer', '/create-room', Icons.public),
      ('Private Room', 'Invite friends with a 6-character code', '/join-room', Icons.lock),
      ('Controlled Game Mode', 'Clearly labeled room with remote admin dice control', '/lobby/CTRL01?controlled=true', Icons.shield),
    ];

    return Scaffold(
      appBar: AppBar(title: const Text('Select Game Mode')),
      body: ListView.separated(
        padding: const EdgeInsets.all(16),
        itemCount: modes.length,
        separatorBuilder: (_, __) => const SizedBox(height: 10),
        itemBuilder: (_, idx) {
          final (title, subtitle, route, icon) = modes[idx];
          final isControlled = title.contains('Controlled');
          return Card(
            child: ListTile(
              leading: Icon(icon, color: isControlled ? LudoTokens.controlledWarning : LudoTokens.primary),
              title: Text(title, style: const TextStyle(fontWeight: FontWeight.bold)),
              subtitle: Text(subtitle),
              trailing: const Icon(Icons.chevron_right),
              onTap: () => context.push(route),
            ),
          );
        },
      ),
    );
  }
}

/// Screen 6: Create Room
class CreateRoomScreen extends StatefulWidget {
  const CreateRoomScreen({super.key});

  @override
  State<CreateRoomScreen> createState() => _CreateRoomScreenState();
}

class _CreateRoomScreenState extends State<CreateRoomScreen> {
  int _maxPlayers = 4;
  String _mode = 'online_fair';

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Create Room')),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            DropdownButtonFormField<String>(
              value: _mode,
              decoration: const InputDecoration(labelText: 'Game Mode'),
              items: const [
                DropdownMenuItem(value: 'online_fair', child: Text('Online Fair Play')),
                DropdownMenuItem(value: 'private_fair', child: Text('Private Fair Play')),
                DropdownMenuItem(value: 'controlled', child: Text('Controlled Game Room')),
              ],
              onChanged: (v) => setState(() => _mode = v ?? 'online_fair'),
            ),
            const SizedBox(height: 16),
            Text('Max Players: $_maxPlayers'),
            Slider(
              value: _maxPlayers.toDouble(),
              min: 2,
              max: 4,
              divisions: 2,
              label: '$_maxPlayers',
              onChanged: (v) => setState(() => _maxPlayers = v.round()),
            ),
            const Spacer(),
            SizedBox(
              width: double.infinity,
              child: ElevatedButton(
                onPressed: () => context.push('/lobby/NEW123?controlled=${_mode == 'controlled'}'),
                child: const Text('Create Room'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Screen 7: Join Room using Room Code
class JoinRoomScreen extends StatelessWidget {
  const JoinRoomScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final controller = TextEditingController();
    return Scaffold(
      appBar: AppBar(title: const Text('Join Room')),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          children: [
            TextField(
              controller: controller,
              maxLength: 6,
              textCapitalization: TextCapitalization.characters,
              decoration: const InputDecoration(labelText: '6-Character Room Code', hintText: 'e.g. CTRL01'),
            ),
            const SizedBox(height: 16),
            SizedBox(
              width: double.infinity,
              child: ElevatedButton(
                onPressed: () {
                  final code = controller.text.trim().toUpperCase();
                  context.push('/lobby/${code.isEmpty ? 'ROOM01' : code}');
                },
                child: const Text('Join Room'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Screen 8: Multiplayer Lobby
class MultiplayerLobbyScreen extends StatelessWidget {
  const MultiplayerLobbyScreen({super.key, required this.roomCode, this.isControlled = false});
  final String roomCode;
  final bool isControlled;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text('Lobby • $roomCode')),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          children: [
            if (isControlled)
              Container(
                width: double.infinity,
                margin: const EdgeInsets.only(bottom: 12),
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: LudoTokens.controlledWarning.withValues(alpha: 0.15),
                  border: Border.all(color: LudoTokens.controlledWarning),
                  borderRadius: BorderRadius.circular(12),
                ),
                child: const Text(
                  'CONTROLLED ROOM: Authorized admins may set dice results in this room.',
                  style: TextStyle(color: LudoTokens.controlledWarning, fontWeight: FontWeight.w600),
                ),
              ),
            const ListTile(leading: Icon(Icons.circle, color: LudoTokens.red), title: Text('Seat 1 — Red'), trailing: Text('Ready')),
            const ListTile(leading: Icon(Icons.circle, color: LudoTokens.green), title: Text('Seat 2 — Green'), trailing: Text('Waiting')),
            const ListTile(leading: Icon(Icons.circle, color: LudoTokens.yellow), title: Text('Seat 3 — Yellow'), trailing: Text('Waiting')),
            const ListTile(leading: Icon(Icons.circle, color: LudoTokens.blue), title: Text('Seat 4 — Blue'), trailing: Text('Waiting')),
            const Spacer(),
            SizedBox(
              width: double.infinity,
              child: ElevatedButton(
                onPressed: () => context.go('/game?mode=${isControlled ? 'controlled' : 'online_fair'}&controlled=$isControlled'),
                child: const Text('Start Match'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Screen 10: Game Results
class GameResultsScreen extends StatelessWidget {
  const GameResultsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Match Results')),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          children: [
            const Card(child: ListTile(leading: Text('#1'), title: Text('Red'), trailing: Text('Winner'))),
            const Card(child: ListTile(leading: Text('#2'), title: Text('Green'))),
            const Spacer(),
            SizedBox(
              width: double.infinity,
              child: ElevatedButton(onPressed: () => context.go('/home'), child: const Text('Back to Home')),
            ),
          ],
        ),
      ),
    );
  }
}

/// Screen 11: Match History
class MatchHistoryScreen extends StatelessWidget {
  const MatchHistoryScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Match History')),
      body: const Center(child: Text('No completed online matches yet.')),
    );
  }
}

/// Screen 12: Settings
class SettingsScreen extends StatefulWidget {
  const SettingsScreen({super.key});

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  bool _sfx = true;
  bool _haptics = true;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Settings')),
      body: ListView(
        children: [
          SwitchListTile(title: const Text('Sound Effects'), value: _sfx, onChanged: (v) => setState(() => _sfx = v)),
          SwitchListTile(title: const Text('Haptics'), value: _haptics, onChanged: (v) => setState(() => _haptics = v)),
        ],
      ),
    );
  }
}
