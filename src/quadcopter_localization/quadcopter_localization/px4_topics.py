"""PX4 topic naming."""


def versioned(topic, msg_type):
    """Return PX4's topic name: it appends _vN once a message's version is > 0."""
    version = getattr(msg_type, 'MESSAGE_VERSION', 0)
    return f'{topic}_v{version}' if version else topic
