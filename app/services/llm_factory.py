from enum import Enum

from langchain_core.language_models import BaseChatModel


class Provider(str, Enum):
    ANTHROPIC = "anthropic"
    OPENAI = "openai"
    GROQ = "groq"
    HUGGINGFACE = "huggingface"


DEFAULT_MODELS = {
    Provider.ANTHROPIC: "claude-sonnet-4-5",
    Provider.OPENAI: "gpt-4o-mini",
    Provider.GROQ: "llama-3.3-70b-versatile",
    Provider.HUGGINGFACE: "meta-llama/Meta-Llama-3-8B-Instruct",
}


def build_llm(
    provider: Provider | str,
    api_key: str,
    model: str | None = None,
    temperature: float = 0.2,
) -> BaseChatModel:
    if not api_key:
        raise ValueError(f"No API key provided for {provider}")

    provider = Provider(provider) if isinstance(provider, str) else provider
    model = model or DEFAULT_MODELS[provider]

    if provider == Provider.ANTHROPIC:
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(model=model, api_key=api_key, temperature=temperature)

    if provider == Provider.OPENAI:
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=model, api_key=api_key, temperature=temperature)

    if provider == Provider.GROQ:
        from langchain_groq import ChatGroq
        return ChatGroq(model=model, api_key=api_key, temperature=temperature)

    if provider == Provider.HUGGINGFACE:
        from langchain_huggingface import ChatHuggingFace, HuggingFaceEndpoint
        endpoint = HuggingFaceEndpoint(
            repo_id=model,
            huggingfacehub_api_token=api_key,
            temperature=temperature,
            max_new_tokens=512,
        )
        return ChatHuggingFace(llm=endpoint)

    raise ValueError(f"Unsupported provider: {provider}")
