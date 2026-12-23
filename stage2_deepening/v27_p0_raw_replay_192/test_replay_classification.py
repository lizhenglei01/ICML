from replay_raw_192 import classify_kind

def test_suffix_does_not_override_metadata():
    assert classify_kind('xxx_bad_Ours', 'healthy') == 'healthy'
    assert classify_kind('xxx_healthy_Ours', 'bad') == 'bad'
    assert classify_kind('xxx_bad_Ours', 'bad') == 'bad'
    assert classify_kind('xxx_healthy_Ours', 'healthy') == 'healthy'

if __name__ == '__main__':
    test_suffix_does_not_override_metadata()
    print('PASS replay classification metadata')
