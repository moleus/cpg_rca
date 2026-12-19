package ReturnedValue;
use strict;
use warnings;
use Exporter 'import';
our @EXPORT_OK=qw(traces candidates mask stale);
my $id=qr/[A-Za-z_][A-Za-z_0-9]*/;
sub frame {
    my ($line)=@_;
    return unless defined $line && $line=~/^\s*at\s+([\w.]+)\.($id)\.(\w+)\(($id)\.java:(\d+)\)/;
    return unless $2 eq $4;
    return [$1,$2,$3,0+$5];
}
sub traces {
    my @lines=split /\R/,$_[0]//'';
    my (@out,%seen);
    for my $i (0..$#lines) {
        next unless $lines[$i]=~/(?:^|[\s:])(?:java\.lang\.)?NullPointerException(?:\s*:|\s*$)/;
        my $a=frame($lines[$i+1]) or next;
        my $b=frame($lines[$i+2]);
        my $key=join('/',@$a,@{$b//[]});
        push @out,[$a,$b] unless $seen{$key}++;
    }
    return @out;
}
sub mask {
    my ($code)=@_;
    $code=~s{("""[\s\S]*?"""|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|//[^\n]*|/\*[\s\S]*?\*/)}{my $token=$1; $token=~s/[^\n]/ /g; $token}ge;
    return ['',split /\n/,$code];
}
sub stale {
    my ($body)=@_;
    $body=~s/\s+//g;
    return 0 unless $body=~/($id)=($id)\.get\(($id)\);if\(\1==null\)\{synchronized\(\2\)\{if\(!\2\.containsKey\(\3\)\)\{/;
    my ($v,$map,$key,$start)=($1,$2,$3,$+[0]);
    my $tail=substr($body,$start);
    my $depth=1;
    for my $i (0..length($tail)-1) {
        my $c=substr($tail,$i,1);
        $depth++ if $c eq '{';
        $depth-- if $c eq '}';
        next if $depth;
        my ($yes,$after)=(substr($tail,0,$i),substr($tail,$i+1));
        return 0 unless $yes=~/\Q$v\E=[^;]+;/ && $yes=~/\Q$map.put($key,$v);\E/;
        return 0 unless $after=~/^\}\}/ && $after=~/return\Q$v\E;/;
        my ($before)=split /return\Q$v\E;/,$after,2;
        return $before!~/\Q$v\E=/ ? 1:0;
    }
    return 0;
}
sub assigned {
    my ($before,$var)=@_;
    my @v=$before=~/(?<![\w.\$])\Q$var\E\s*=(?!=)\s*([^;]*);/g;
    return unless @v==1 && $v[0]=~/^(?:this\s*\.\s*)?($id)\s*\([^();]*\)\s*$/;
    return $1;
}
sub enclosing {
    my ($rows,$frame)=@_;
    my @m=grep { $_->[0]<=$frame->[3] && $frame->[3]<=$_->[1] && $_->[2] eq $frame->[2] } @$rows;
    return @m==1 ? $m[0] : undef;
}
sub candidates {
    my ($source,$rows,$a,$b)=@_;
    my $code=mask($source);
    return unless $source=~/^\s*package\s+\Q$a->[0]\E\s*;/m;
    my $top=enclosing($rows,$a) or return;
    my $at=$code->[$a->[3]] // return;
    my $before=join "\n",@$code[$top->[0]..$a->[3]-1];
    my %calls;
    while ($at=~/(?<![\w.\$])(?:this\s*\.\s*)?($id)\s*\([^();]*\)\s*\./g) {
        $calls{$1}='inline';
    }
    while ($at=~/(?<![\w.\$])($id)\s*\./g) {
        my $var=$1;
        if (my $c=assigned($before,$var)) {
            $calls{$c}='local';
            next;
        }
        next unless $b && $a->[0] eq $b->[0] && $a->[1] eq $b->[1];
        my $caller=enclosing($rows,$b) or next;
        next unless $before=~/\b\Q$a->[2]\E\s*\(([^()]*)\)/;
        my @formals=split /,/,$1;
        next if $before=~/(?<![\w.\$])\Q$var\E\s*=(?!=)/;
        my $site=$code->[$b->[3]]//'';
        my @args=$site=~/(?<![\w.\$])(?:this\s*\.\s*)?\Q$a->[2]\E\s*\(([^()]*)\)/g;
        next unless @args==1;
        my @argsv=split /,/,$args[0];
        next unless @formals==@argsv;
        for my $j (0..$#formals) {
            next unless $formals[$j]=~/\s\Q$var\E\s*$/ && $argsv[$j]=~/^\s*($id)\s*$/;
            my $actual=$1;
            my $c=assigned(join("\n",@$code[$caller->[0]..$b->[3]-1]),$actual) or next;
            $calls{$c}='argument';
        }
    }
    my @out;
    for my $n (sort keys %calls) {
        my @m=grep { $_->[2] eq $n } @$rows;
        next unless @m==1 && $m[0][4] && !$m[0][5];
        my $body=join "\n",@$code[$m[0][0]..$m[0][1]];
        next unless $body=~/\breturn\s+[^;]+;/;
        push @out,[$m[0][3],$calls{$n},stale($body)];
    }
    return @out;
}
1;
