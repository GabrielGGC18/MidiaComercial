from .models import AgentConversation, AgentMessage
from .providers import answer


def ask(user, text: str, conversation_id=None) -> AgentMessage:
    conv = AgentConversation.objects.filter(pk=conversation_id, user=user).first() if conversation_id else None
    conv = conv or AgentConversation.objects.create(user=user)
    history = [{"role": m.role, "content": m.content} for m in conv.messages.all()][-10:]
    AgentMessage.objects.create(conversation=conv, role="user", content=text)
    reply, calls = answer(text, user, history)
    return AgentMessage.objects.create(conversation=conv, role="assistant", content=reply, tool_calls=calls)
