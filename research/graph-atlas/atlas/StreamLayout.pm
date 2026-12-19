package StreamLayout;
use strict;
use warnings;
use Exporter 'import';
our @EXPORT_OK=qw(layouts);

my %size=(Boolean=>1, Byte=>1, Short=>2, Char=>2, Int=>4, Float=>4, Long=>8, Double=>8);
my $kind=qr/(?:Boolean|Byte|Short|Char|Int|Float|Long|Double)/;
sub width {
    my $n=0;
    $n+=$size{$_} for split / /,shift;
    return $n;
}
sub layouts {
    my ($code,$frames)=@_;
    return () unless @$frames && $code =~ /read(?:Unsigned)?Byte/ && $code =~ /write/;
    $code =~ s/\r\n?/\n/g;
    $code =~ s{("""[\s\S]*?"""|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|//[^\n]*|/\*[\s\S]*?\*/)}{my $token=$1; $token=~s/[^\n]/ /g; $token}ge;
    my (%writers,%readers,@copies,@out);
    my ($depth,$start,$types)=(0,0,0);
    while ($code =~ /([{}])/g) {
        if ($1 eq '{') {
            ++$depth;
            return () if $depth==1 && ++$types>1;
            if ($depth==2) {
                $start=pos($code);
                $start=undef unless substr($code,0,$start-1)=~/\)\s*(?:throws\s+[\w.,\s]+)?\s*$/;
            }
            next;
        }
        next unless --$depth==1 && defined $start;
        my $method=substr($code,$start,$-[0]-$start);
        next if $method =~ /\b(?:class|interface|enum|record)\s+\w+\s*\{|->\s*\{|new\s+[\w.<>]+\s*\([^;{}]*\)\s*\{/;
        my $first=1+(substr($code,0,$start)=~tr/\n//);
        while ($method =~ /\bif\s*\(([^{};]*)\)\s*\{([^{}]*)\}/g) {
            my ($cond,$body,$at)=($1,$2,$-[0]);
            my $line=$first+(substr($method,0,$at)=~tr/\n//);
            next if $body =~ /\b(?:if|for|switch|while|do|try|throw|break|continue)\b|\?/;
            if ($body =~ s/^\s*(\w+)\s*\.\s*write(?:Byte)?\s*\(\s*([A-Z][A-Z0-9_]*)\s*\)\s*;//) {
                my ($dst,$marker)=($1,$2);
                my @fields;
                while ($body =~ s/^\s*\Q$dst\E\s*\.\s*write($kind)\s*\(([^;]*)\)\s*;//) {
                    my ($field,$arg)=($1,$2);
                    if ($arg =~ /\b\Q$dst\E\b/) {
                        @fields=();
                        last;
                    }
                    push @fields,$field;
                }
                push @{$writers{$marker}},[$line,join(' ',@fields)] if @fields && $body !~ /\S/;
                next;
            }
            my ($var,$marker)=$cond=~/^\s*([a-z]\w*)\s*==\s*([A-Z][A-Z0-9_]*)\s*$/;
            ($marker,$var)=$cond=~/^\s*([A-Z][A-Z0-9_]*)\s*==\s*([a-z]\w*)\s*$/ unless $var;
            next unless $var;
            my $prefix=substr($method,0,$at);
            my ($src)=$prefix=~/\b\Q$var\E\s*=\s*(\w+)\s*\.\s*read(?:Unsigned)?Byte\s*\(\s*\)\s*;/;
            next unless $src;
            my ($dst)=$prefix=~/\b(\w+)\s*\.\s*write(?:Byte)?\s*\(\s*\Q$var\E\s*\)\s*;/;
            my $seen=grep {$_->[0]<=$line && $line<=$_->[1]} @$frames;
            my @fields;
            if ($dst) {
                next if $seen || $src eq $dst;
                while ($body =~ s/^\s*\Q$dst\E\s*\.\s*write($kind)\s*\(\s*\Q$src\E\s*\.\s*read\1\s*\(\s*\)\s*\)\s*;//) {
                    push @fields,$1;
                }
                push @copies,[$line,$marker,join(' ',@fields)] if @fields && $body !~ /\S/;
            } elsif ($seen) {
                while ($body =~ s/\b\Q$src\E\s*\.\s*read($kind)\s*\(\s*\)/0/) {
                    push @fields,$1;
                }
                push @{$readers{$marker}},[$line,join(' ',@fields)] if @fields && $body !~ /\b\Q$src\E\b|\bwrite\w*\s*\(/;
            }
        }
    }
    for my $copy (@copies) {
        my ($line,$marker,$fields)=@$copy;
        next unless $writers{$marker} && @{$writers{$marker}}==1 && $readers{$marker};
        my ($writer,$layout)=@{$writers{$marker}[0]};
        next if grep {$_->[1] ne $layout} @{$readers{$marker}};
        next if width($fields)==width($layout);
        push @out,[$line,$marker,$writer,join(' ',map {$_->[0]} @{$readers{$marker}}),$fields,$layout,width($fields),width($layout)];
    }
    return @out;
}
1;
