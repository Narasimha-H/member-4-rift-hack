from pydantic import BaseModel
from typing import Optional

class X(BaseModel):
    name: Optional[str] = None

print('fields:', X.__fields__)