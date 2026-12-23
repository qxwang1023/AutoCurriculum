"""A small visible-state fuel grouping. No launch lists, search or action values."""


def make(spec):
    height,speed,offset=spec["height"],spec["speed"],spec["offset"]
    bias=spec.get("bias",0)
    minimum=spec.get("minimum",3)
    maximum=spec.get("maximum",25)
    low=spec.get("low",3)
    if (any(type(x) is not int for x in (height,speed,offset,bias,minimum,maximum,low))
            or not (1<=height<=12 and 0<=speed<=10 and 0<=offset<=8 and -24<=bias<=24
                    and low in (2,3,4) and low<=minimum<=maximum<=25)):
        raise ValueError("invalid groups for available fuel")

    def group(h,v,f):
        if f<low:
            return f
        upper=f>=maximum or f>=minimum and (f+offset)**2>=height*h+speed*v*v+bias
        return low+int(upper)
    return group
