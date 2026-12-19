package MapLifecycle;
use strict;
use warnings;
use Exporter 'import';
our @EXPORT_OK=qw(wrappers);

sub wrappers {
    my ($body,$frames)=@_;
    $body =~ s/\r\n?/\n/g;
    $body =~ s{(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|//[^\n]*|/\*.*?\*/)}{my $z=$&; $z=~s/[^\n]/ /g; $z}ges;
    my @lines=split /\n/,$body;
    my (%key,%writes,%types,@found);
    while ($body =~ /\b(?:\w+)?Map\s*<\s*(\w+)\s*,[^;<>{}]+>\s*(\w+)\s*[;=]/g) {
        push @{$types{$2}},$1;
    }
    for my $map (sort keys %types) {
        next unless @{$types{$map}}==1;
        $key{$map}=$types{$map}[0];
        for my $span (@$frames) {
            my ($lo,$hi)=@$span;
            next unless $lo>0 && $hi>=$lo && $hi<=@lines;
            for my $line ($lo..$hi) {
                $writes{$map}{$line}=1 if $lines[$line-1]=~/\b\Q$map\E\s*\.\s*put(?:IfAbsent)?\s*\(/;
            }
        }
    }
    for my $map (sort keys %writes) {
        my $type=$key{$map};
        for my $i (0..$#lines) {
            next unless $lines[$i] =~ /\b(\w+)\s*\([^()]*\b(\w+)\s*<\s*\Q$type\E\s*>\s+(\w+)\s*[,)]/;
            my ($method,$wrapper,$param)=($1,$2,$3);
            next if $wrapper eq $type || $type eq 'Object';
            my $start=$-[0];
            my ($depth,$open)=(0,0);
            my @lookups;
            for my $j ($i..$#lines) {
                my $text=$i==$j ? substr($lines[$j],$start) : $lines[$j];
                while ($text=~/([{};])/g) {
                    if ($1 eq '{') {
                        $open=1;
                        $depth++;
                    } elsif (($1 eq '}' && --$depth<=0) || ($1 eq ';' && !$open)) {
                        $text=substr($text,0,$-[0]);
                        $open=1;
                        last;
                    }
                }
                while ($text =~ /\b\Q$map\E\s*\.\s*(containsKey|get|remove)\s*\(\s*\Q$param\E\s*\)/g) {
                    push @lookups,[$1,$j+1];
                }
                last if $open && $depth<=0;
            }
            next unless @lookups && $open && $depth==0;
            my @writer=sort {$a<=>$b} keys %{$writes{$map}};
            push @found,[$method,$i+1,$map,$type,$wrapper,join(' ',@writer),join(' ',map {join('@',@$_)} @lookups)];
        }
    }
    return @found;
}

1;
