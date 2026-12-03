"""Lazy registry: avoid importing unused Habitat training baselines."""
def get_policy(name):
    if name != 'InternVLAN1_Policy':
        raise ValueError(name)
    from .basemodel.internvla_n1.internvla_n1_policy import InternVLAN1Net
    return InternVLAN1Net

def get_config(name):
    if name != 'InternVLAN1_Policy':
        raise ValueError(name)
    from .basemodel.internvla_n1.internvla_n1_policy import InternVLAN1ModelConfig
    return InternVLAN1ModelConfig
