"""Small typed formula algebra for the existing ledger. No evaluation of submitted strings."""
from collections import Counter
from openpyxl.formula.tokenizer import Tokenizer
from openpyxl.utils.cell import range_boundaries, get_column_letter


def add(a,b,sign=1):
    out = Counter(a)
    for k,v in b.items():
        out[k] += sign*v
    return out


class Expression:
    def __init__(self, text, sheet, prior):
        if not isinstance(text,str) or not text.startswith('=') or len(text)>2048 or '#REF!' in text.upper():
            raise ValueError('not a live formula')
        self.tokens = [x for x in Tokenizer(text).items if x.type != 'WHITE-SPACE']
        self.sheet = sheet
        self.prior = prior
        self.at = 0
        self.reads = set()

    def peek(self):
        return self.tokens[self.at].value.upper() if self.at < len(self.tokens) else None

    def take(self):
        t = self.tokens[self.at]
        self.at += 1
        return t

    def block(self, token):
        ref = token.replace('$','')
        sheet, sep, span = ref.rpartition('!')
        sheet = sheet.strip("'") if sep else self.sheet
        c1,r1,c2,r2 = range_boundaries(span.upper())
        if not (1<=r1<=r2<=500 and 1<=c1<=c2<=50 and (r2-r1+1)*(c2-c1+1)<=500):
            raise ValueError('unbounded reference')
        return [(sheet,get_column_letter(j)+str(i)) for i in range(r1,r2+1) for j in range(c1,c2+1)]

    def atom(self, in_sum):
        t = self.take()
        label = t.value.upper()
        if t.type=='OPERATOR-PREFIX' and label in ('+','-'):
            return add({}, self.atom(in_sum), 1 if label=='+' else -1)
        if t.type=='OPERAND' and t.subtype=='RANGE':
            cells = self.block(t.value)
            if not in_sum and len(cells)!=1:
                raise ValueError('ambiguous range')
            out = Counter()
            for cell in cells:
                self.reads.add(cell)
                out=add(out,self.prior.get(cell,Counter({cell:1})))
            return out
        if t.type=='OPERAND' and t.subtype=='NUMBER' and float(t.value)==0:
            return Counter()
        if t.subtype!='OPEN' or label not in ('(','SUM(','COUNTA(','ROUND('):
            raise ValueError('other formula syntax')
        if label=='COUNTA(':
            token = self.take()
            if token.subtype!='RANGE':
                raise ValueError('nonrange count')
            cells = self.block(token.value)
            self.reads.update(cells)
            result = Counter({('COUNTA',tuple(cells)):1})
        else:
            result = self.expr(label=='SUM(')
            if label=='SUM(':
                while self.peek()==',':
                    self.take()
                    result=add(result,self.expr(True))
            if label=='ROUND(':
                if self.take().value!=',' or not self.take().value.isdigit():
                    raise ValueError('non-integral rounding')
        if self.take().value!=')':
            raise ValueError('missing closing parenthesis')
        return result

    def expr(self,in_sum=False):
        a = self.atom(in_sum)
        while self.peek() in ('+','-'):
            op=self.take().value
            a=add(a,self.atom(in_sum),1 if op=='+' else -1)
        return a

    def parse(self):
        value=self.expr()
        if self.at!=len(self.tokens):
            raise ValueError('trailing tokens')
        return {k:v for k,v in value.items() if v}


def proof(value, expected, sheet, prior):
    ref = Expression(expected,sheet,prior)
    want = ref.parse()
    if value==expected:
        return True, want, 'identical'
    try:
        alt=Expression(value,sheet,prior)
        actual=alt.parse()
        # Only the ledger's additive prefix may be unfolded across preceding cumulative rows.
        direct = alt.reads == ref.reads
        def legal(k):
            return (k in ref.reads or k in prior or k in want) and k[0] == sheet
        expandable = sheet=='工时流水' and len(want)>1 and all(legal(k) for k in alt.reads)
        equal = actual==want and (direct or expandable)
        return equal, want, 'same_linear_map' if equal else 'dependency_or_value'
    except Exception as exc:
        return False, want, type(exc).__name__


def audit_formulae(book, reference, n):
    sheet = '工时流水'
    keys = [(sheet,f'F{i}') for i in range(6,n+7)]
    aliases = {}
    audit = []
    rest = [(s.title,c.coordinate) for s in reference for c in s._cells.values()
            if c.data_type=='f' and (s.title,c.coordinate) not in keys]
    for sh, addr in keys+rest:
        value = book[sh][addr].value
        expected = reference[sh][addr].value
        context = aliases if (sh,addr) in keys else {}
        ok, coefficients, basis=proof(value,expected,sh,context)
        if (sh,addr) in keys:
            aliases[sh,addr]=coefficients
        audit.append(dict(sheet=sh,cell=addr,observed=value,expected=expected,ok=ok,basis=basis))
    return audit
