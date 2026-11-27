import threading


class ChatRoomManager:

    def __init__(self):

        self.rooms = {
            "general": set(),
            "project": set(),
            "gaming": set()
        }

        self.lock = threading.Lock()

    def create_room(self, room_name):

        room_name = room_name.strip()

        if not room_name:
            return False, "Room name cannot be empty."

        with self.lock:

            if room_name in self.rooms:
                return False, "Room already exists."

            self.rooms[room_name] = set()

        return True, f"Room '{room_name}' created."

    def join_room(self, username, room_name):

        with self.lock:

            if room_name not in self.rooms:
                return False, "Room does not exist."

            self.rooms[room_name].add(username)

        return True, f"You joined room '{room_name}'."

    def leave_room(self, username, room_name):

        with self.lock:

            if room_name not in self.rooms:
                return False, "Room does not exist."

            self.rooms[room_name].discard(username)

        return True, f"You left room '{room_name}'."

    def remove_user(self, username):

        with self.lock:

            for room in self.rooms.values():
                room.discard(username)

    def get_rooms(self):

        with self.lock:
            return list(self.rooms.keys())

    def get_room_users(self, room_name):

        with self.lock:

            if room_name not in self.rooms:
                return []

            return list(self.rooms[room_name])

    def get_user_rooms(self, username):

        with self.lock:

            result = []

            for room_name, users in self.rooms.items():

                if username in users:
                    result.append(room_name)

            return result
