import typing
from typing import Optional, get_origin, get_args
print('typing module file:', typing.__file__)
print('Optional repr:', Optional)
print('get_origin(Optional):', get_origin(Optional))
print('get_args(Optional):', get_args(Optional))
print('typing.Version:', getattr(typing, '__spec__', 'no spec'))
