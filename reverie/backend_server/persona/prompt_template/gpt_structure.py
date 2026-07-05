"""
Author: Joon Sung Park (joonspk@stanford.edu)

File: gpt_structure.py
Description: Wrapper functions for calling OpenAI APIs.
"""
import json
import hashlib
import math
import random
import time 

from utils import *
import utils
import runtime_status
from persona.prompt_template import prompt_locale
from game.llm_provider import get_provider
from game.llm_model_ids import normalize_model_id


def _active_chat_model():
  utils.reload_llm_runtime_config()
  return normalize_model_id(utils.llm_provider_name, utils.chat_model)


def _active_gpt4_model():
  utils.reload_llm_runtime_config()
  return normalize_model_id(utils.llm_provider_name, utils.gpt4_model)

def _effective_max_tokens(max_tokens, model):
  if max_tokens is None:
    return None
  try:
    from utils import llm_min_max_tokens, llm_reasoning_model_substrings
  except ImportError:
    llm_min_max_tokens = 128
    llm_reasoning_model_substrings = ("reasoner", "o1", "o3")
  model_l = (model or "").lower()
  if any(tag in model_l for tag in llm_reasoning_model_substrings):
    return max(max_tokens, 4096)
  return max(max_tokens, llm_min_max_tokens)


def _chat_completion(prompt, model, temperature=None, max_tokens=None,
                     top_p=None, frequency_penalty=None,
                     presence_penalty=None, stop=None):
  max_tokens = _effective_max_tokens(max_tokens, model)

  utils.reload_llm_runtime_config()
  if not utils.llm_configured():
    return ""

  model = normalize_model_id(utils.llm_provider_name, model)

  call_start = time.time()
  ctx = runtime_status.peek_llm_call_context()
  caller = ctx.get("call_type", "gpt_structure")
  try:
    messages = []
    sys_content = prompt_locale.system_message()
    if sys_content:
      messages.append({"role": "system", "content": sys_content})
    messages.append(
      {"role": "user", "content": prompt_locale.wrap_user_prompt(prompt)})

    provider = get_provider()
    content = provider.chat_completion(
      messages,
      model,
      temperature=temperature,
      max_tokens=max_tokens,
      top_p=top_p,
      frequency_penalty=frequency_penalty,
      presence_penalty=presence_penalty,
      stop=stop,
      caller=caller,
    )
  except Exception as exc:
    runtime_status.record_llm_call(
      model, 0, 0, time.time() - call_start,
      ok=False, note=type(exc).__name__, prompt=prompt, response=str(exc),
      call_type=ctx.get("call_type", ""),
      owner=ctx.get("owner", ""),
      category=ctx.get("category", ""))
    runtime_status.log_event("ERROR", f"大模型请求失败：{exc}")
    raise

  from game import llm_meter
  delta = llm_meter.meter_delta()
  runtime_status.record_llm_call(
    model,
    delta.get("prompt_tokens", 0),
    delta.get("completion_tokens", 0),
    time.time() - call_start,
    prompt=prompt,
    response=content,
    call_type=ctx.get("call_type", ""),
    owner=ctx.get("owner", ""),
    category=ctx.get("category", ""),
  )
  return content

def temp_sleep(seconds=0.1):
  try:
    from utils import llm_request_delay_sec
    seconds = llm_request_delay_sec
  except ImportError:
    pass
  if seconds > 0:
    time.sleep(seconds)

def ChatGPT_single_request(prompt, max_tokens=None): 
  temp_sleep()
  return _chat_completion(prompt, _active_chat_model(), max_tokens=max_tokens)


# ============================================================================
# #####################[SECTION 1: CHATGPT-3 STRUCTURE] ######################
# ============================================================================

def GPT4_request(prompt): 
  """
  Given a prompt and a dictionary of GPT parameters, make a request to OpenAI
  server and returns the response. 
  ARGS:
    prompt: a str prompt
    gpt_parameter: a python dictionary with the keys indicating the names of  
                   the parameter and the values indicating the parameter 
                   values.   
  RETURNS: 
    a str of GPT-3's response. 
  """
  temp_sleep()

  try: 
    return _chat_completion(prompt, _active_gpt4_model())
  
  except: 
    print ("ChatGPT ERROR")
    return "ChatGPT ERROR"


def ChatGPT_request(prompt, max_tokens=None): 
  """
  Given a prompt and a dictionary of GPT parameters, make a request to OpenAI
  server and returns the response. 
  ARGS:
    prompt: a str prompt
    gpt_parameter: a python dictionary with the keys indicating the names of  
                   the parameter and the values indicating the parameter 
                   values.   
  RETURNS: 
    a str of GPT-3's response. 
  """
  # temp_sleep()
  try: 
    return _chat_completion(prompt, _active_chat_model(), max_tokens=max_tokens)
  
  except: 
    print ("ChatGPT ERROR")
    return "ChatGPT ERROR"


def GPT4_safe_generate_response(prompt, 
                                   example_output,
                                   special_instruction,
                                   repeat=3,
                                   fail_safe_response="error",
                                   func_validate=None,
                                   func_clean_up=None,
                                   verbose=False): 
  prompt = 'GPT-3 Prompt:\n"""\n' + prompt + '\n"""\n'
  prompt += (
    f"{prompt_locale.json_special_instruction(special_instruction)}\n"
    if prompt_locale.is_zh()
    else f"Output the response to the prompt above in json. {special_instruction}\n")
  prompt += (
    f"{prompt_locale.JSON_EXAMPLE_ZH}\n"
    if prompt_locale.is_zh()
    else "Example output json:\n")
  prompt += '{"output": "' + str(example_output) + '"}'

  if verbose: 
    print ("CHAT GPT PROMPT")
    print (prompt)

  for i in range(repeat): 

    try: 
      curr_gpt_response = GPT4_request(prompt).strip()
      end_index = curr_gpt_response.rfind('}') + 1
      curr_gpt_response = curr_gpt_response[:end_index]
      curr_gpt_response = json.loads(curr_gpt_response)["output"]
      
      if func_validate(curr_gpt_response, prompt=prompt): 
        return func_clean_up(curr_gpt_response, prompt=prompt)
      
      if verbose: 
        print ("---- repeat count: \n", i, curr_gpt_response)
        print (curr_gpt_response)
        print ("~~~~")

    except: 
      pass

  return False


def ChatGPT_safe_generate_response(prompt, 
                                   example_output,
                                   special_instruction,
                                   repeat=3,
                                   fail_safe_response="error",
                                   func_validate=None,
                                   func_clean_up=None,
                                   verbose=False,
                                   max_tokens=None): 
  # prompt = 'GPT-3 Prompt:\n"""\n' + prompt + '\n"""\n'
  prompt = '"""\n' + prompt + '\n"""\n'
  prompt += (
    f"{prompt_locale.json_special_instruction(special_instruction)}\n"
    if prompt_locale.is_zh()
    else f"Output the response to the prompt above in json. {special_instruction}\n")
  prompt += (
    f"{prompt_locale.JSON_EXAMPLE_ZH}\n"
    if prompt_locale.is_zh()
    else "Example output json:\n")
  prompt += '{"output": "' + str(example_output) + '"}'

  if verbose: 
    print ("CHAT GPT PROMPT")
    print (prompt)

  for i in range(repeat): 

    try: 
      curr_gpt_response = ChatGPT_request(prompt, max_tokens=max_tokens).strip()
      end_index = curr_gpt_response.rfind('}') + 1
      curr_gpt_response = curr_gpt_response[:end_index]
      curr_gpt_response = json.loads(curr_gpt_response)["output"]

      # print ("---ashdfaf")
      # print (curr_gpt_response)
      # print ("000asdfhia")
      
      if func_validate(curr_gpt_response, prompt=prompt): 
        return func_clean_up(curr_gpt_response, prompt=prompt)
      
      if verbose: 
        print ("---- repeat count: \n", i, curr_gpt_response)
        print (curr_gpt_response)
        print ("~~~~")

    except: 
      pass

  return False


def ChatGPT_safe_generate_response_OLD(prompt, 
                                   repeat=3,
                                   fail_safe_response="error",
                                   func_validate=None,
                                   func_clean_up=None,
                                   verbose=False): 
  if verbose: 
    print ("CHAT GPT PROMPT")
    print (prompt)

  for i in range(repeat): 
    try: 
      curr_gpt_response = ChatGPT_request(prompt).strip()
      if func_validate(curr_gpt_response, prompt=prompt): 
        return func_clean_up(curr_gpt_response, prompt=prompt)
      if verbose: 
        print (f"---- repeat count: {i}")
        print (curr_gpt_response)
        print ("~~~~")

    except: 
      pass
  print ("FAIL SAFE TRIGGERED") 
  return fail_safe_response


# ============================================================================
# ###################[SECTION 2: ORIGINAL GPT-3 STRUCTURE] ###################
# ============================================================================

def GPT_request(prompt, gpt_parameter): 
  """
  Given a prompt and a dictionary of GPT parameters, make a request to OpenAI
  server and returns the response. 
  ARGS:
    prompt: a str prompt
    gpt_parameter: a python dictionary with the keys indicating the names of  
                   the parameter and the values indicating the parameter 
                   values.   
  RETURNS: 
    a str of GPT-3's response. 
  """
  temp_sleep()
  try: 
    return _chat_completion(
             prompt,
             _active_chat_model(),
             temperature=gpt_parameter.get("temperature"),
             max_tokens=gpt_parameter.get("max_tokens"),
             top_p=gpt_parameter.get("top_p"),
             frequency_penalty=gpt_parameter.get("frequency_penalty"),
             presence_penalty=gpt_parameter.get("presence_penalty"),
             stop=gpt_parameter.get("stop"))
  except: 
    print ("TOKEN LIMIT EXCEEDED")
    return "TOKEN LIMIT EXCEEDED"


def generate_prompt(curr_input, prompt_lib_file): 
  """
  Takes in the current input (e.g. comment that you want to classifiy) and 
  the path to a prompt file. The prompt file contains the raw str prompt that
  will be used, which contains the following substr: !<INPUT>! -- this 
  function replaces this substr with the actual curr_input to produce the 
  final promopt that will be sent to the GPT3 server. 
  ARGS:
    curr_input: the input we want to feed in (IF THERE ARE MORE THAN ONE
                INPUT, THIS CAN BE A LIST.)
    prompt_lib_file: the path to the promopt file. 
  RETURNS: 
    a str prompt that will be sent to OpenAI's GPT server.  
  """
  if type(curr_input) == type("string"): 
    curr_input = [curr_input]
  curr_input = [str(i) for i in curr_input]

  resolved = prompt_locale.resolve_prompt_path(prompt_lib_file)
  try:
    f = open(resolved, "r", encoding="utf-8")
  except OSError:
    f = open(prompt_lib_file, "r", encoding="utf-8")
  prompt = f.read()
  f.close()
  for count, i in enumerate(curr_input):   
    prompt = prompt.replace(f"!<INPUT {count}>!", i)
  if "<commentblockmarker>###</commentblockmarker>" in prompt: 
    prompt = prompt.split("<commentblockmarker>###</commentblockmarker>")[1]
  return prompt.strip()


def safe_generate_response(prompt, 
                           gpt_parameter,
                           repeat=5,
                           fail_safe_response="error",
                           func_validate=None,
                           func_clean_up=None,
                           verbose=False): 
  if verbose: 
    print (prompt)

  for i in range(repeat): 
    curr_gpt_response = GPT_request(prompt, gpt_parameter)
    if func_validate(curr_gpt_response, prompt=prompt): 
      return func_clean_up(curr_gpt_response, prompt=prompt)
    if verbose: 
      print ("---- repeat count: ", i, curr_gpt_response)
      print (curr_gpt_response)
      print ("~~~~")
  return fail_safe_response


def chat_json(prompt, model=None, special_instruction="",
              example_output=None, repeat=3, caller="stl_chat_json",
              max_tokens=1024):
  """
  STL helper: request JSON object from LLM; returns parsed dict or {}.
  """
  model = model or _active_chat_model()
  wrapped = '"""\n' + prompt + '\n"""\n'
  if prompt_locale.is_zh():
    wrapped += prompt_locale.json_special_instruction(special_instruction) + "\n"
  else:
    wrapped += f"Output json. {special_instruction}\n"
  if example_output is not None:
    wrapped += "Example: " + json.dumps(example_output, ensure_ascii=False)

  for _ in range(repeat):
    try:
      with runtime_status.llm_call_context(caller, "STL", "world"):
        raw = _chat_completion(wrapped, model, max_tokens=max_tokens)
      start = raw.find("{")
      end = raw.rfind("}") + 1
      if start >= 0 and end > start:
        return json.loads(raw[start:end])
    except Exception:
      pass
  return {}


def _local_hash_embedding(text, dimensions=1536):
  vector = [0.0] * dimensions
  tokens = text.lower().split()
  if not tokens:
    tokens = ["this", "is", "blank"]

  for token in tokens:
    digest = hashlib.sha256(token.encode("utf-8")).digest()
    index = int.from_bytes(digest[:4], "big") % dimensions
    sign = 1.0 if digest[4] % 2 == 0 else -1.0
    vector[index] += sign

  norm = math.sqrt(sum(value * value for value in vector))
  if norm == 0:
    return vector
  return [value / norm for value in vector]


def get_embedding(text, model=None):
  text = text.replace("\n", " ")
  if not text: 
    text = "this is blank"
  model = model or embedding_model
  if embedding_provider == "local_hash":
    return _local_hash_embedding(text)
  from game.llm_provider import create_embedding
  return create_embedding(text, model)


if __name__ == '__main__':
  gpt_parameter = {"engine": "text-davinci-003", "max_tokens": 50, 
                   "temperature": 0, "top_p": 1, "stream": False,
                   "frequency_penalty": 0, "presence_penalty": 0, 
                   "stop": ['"']}
  curr_input = ["driving to a friend's house"]
  prompt_lib_file = "prompt_template/test_prompt_July5.txt"
  prompt = generate_prompt(curr_input, prompt_lib_file)

  def __func_validate(gpt_response): 
    if len(gpt_response.strip()) <= 1:
      return False
    if len(gpt_response.strip().split(" ")) > 1: 
      return False
    return True
  def __func_clean_up(gpt_response):
    cleaned_response = gpt_response.strip()
    return cleaned_response

  output = safe_generate_response(prompt, 
                                 gpt_parameter,
                                 5,
                                 "rest",
                                 __func_validate,
                                 __func_clean_up,
                                 True)

  print (output)




















