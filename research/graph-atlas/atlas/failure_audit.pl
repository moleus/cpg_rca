use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

my $path='whole/results';
my $out="$path/failure-signals";
my @flags=qw(negative_end charset cast initialization);
my @variants=qw(baseline original recovered paths);
my @columns=qw(reports pool added_lines triggers matched matched_edit marked invalid prior hits gains losses);
my %stats;
my %examples=map {$_=>1} qw(OODT-427 HOP-4189 HOP-4489 CELEBORN-2248);
sub add {
    my ($group,$r,$v)=@_;
    my $o=$stats{"$group,$r->{base},$v"}//=[(0)x@columns];
    my ($a,$b)=map {0<$_ && $_<=10} @$r{'baseline',$v};
    my @n=(1,$r->{pool},$r->{additions},length($r->{after})>0,$r->{marked}>0,
        $r->{edited}>0,$r->{marked},$r->{invalid},$a,$b,!$a&&$b,$a&&!$b);
    $o->[$_]+=$n[$_] for 0..$#columns;
}
for my $w (qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth)) {
    my $audit=index_by("$path/$w/all-audit.csv",'issue');
    my $late=$w eq 'fourteenth' || $w eq 'fifteenth';
    my $pred=$w eq 'fourteenth'?'development':'cases';
    my $fusion=$late ? index_by("$path/transfer/$pred.csv",'issue') : {};
    my $ranks=index_by("$out/$w.csv",qw(issue base));
    my $marks=index_by("$out/$w-matches.tsv",qw(issue id));
    my $targets=index_by("$path/$w/targets.tsv.gz",qw(issue method));
    my (%counts,%seen);
    for my $r (values %$marks) {
        my $k=$r->{issue};
        die "unexpected mark" unless $r->{wave} eq $w && $audit->{$k}{primary} && $r->{id}=~/^[1-9]\d*$/;
        die "mark $k" if !grep {$r->{$_}>0} @flags;
        die "flag $k" if grep {$r->{$_}!~/^[012]$/} @flags;
        die "edit $k" unless $r->{edited}=~/^[01]$/ && !$seen{"$k/$r->{method}"}++
            && !!$r->{edited}==!!$targets->{"$k/$r->{method}"};
        die "path $k" unless $r->{path}=~/^-?\d+$/;
        ++$counts{$k}{marked};
        $counts{$k}{edited}+=$r->{edited};
        for my $flag (@flags) {
            next unless $r->{$flag};
            die "$k $flag" unless $ranks->{"$k/initialized"}{after}=~/\b\Q$flag\E\b/;
        }
    }
    for my $k (sort keys %$audit) {
        my $ref=$audit->{$k};
        next unless $ref->{primary};
        my @base=('initialized');
        push @base,'fusion' if $late;
        my $first=$ranks->{"$k/initialized"};
        for my $b (@base) {
            my $r=delete $ranks->{"$k/$b"} or die "missing $k $b";
            die "input $k" unless $w eq $r->{wave} && $ref->{repo} eq $r->{repo} && $ref->{pool}==$r->{pool};
            die "inconsistent $k" if grep {$r->{$_} ne $first->{$_}} qw(observed additions invalid before after marked edited);
            die "counts $k" if grep {$r->{$_}!=($counts{$k}{$_}//0)} qw(marked edited);
            my $f=$b eq 'fusion' ? delete($fusion->{$k}) : $ref;
            die "prior $k" unless $f && $r->{baseline}==$f->{$b};
            die "mapping $k" if $r->{edited}>$ref->{mapped} || $r->{marked}>$r->{pool};
            die "unmarked $k" if !$r->{marked} && grep {$r->{$_}!=$r->{baseline}} @variants;
            die "no trigger $k" if !$r->{before} && $r->{original}!=$r->{baseline};
            die "no extra lines $k" if !$r->{additions} && $r->{original}!=$r->{recovered};
            die "unexpected path change $k" if $r->{paths}!=$r->{recovered};
            die "unknown signal $k" if grep {my $v=$_; !grep {$_ eq $v} @flags} split ' ',$r->{after};
            for my $v (@variants) {
                die "bounds $k" unless $r->{$v}=~/^\d+$/ && $r->{$v}<=$r->{pool} && !!$r->{$v}==!!$ref->{mapped};
                if ($v eq 'paths' || $v eq 'recovered') {
                    die "promotion $k" if $r->{edited} ? $r->{$v}>$r->{marked}
                        : $r->{$v}<$r->{baseline} || $r->{$v}>$r->{baseline}+$r->{marked};
                }
                add('all',$r,$v);
                add($w,$r,$v);
                add($w eq 'fifteenth'?'latest':'earlier',$r,$v);
                add($examples{$k}?'examples':'other',$r,$v);
                add('outside',$r,$v) if $ref->{outside};
                add("flag/$_",$r,$v) for split ' ',$r->{after};
            }
        }
        delete $counts{$k};
    }
    die "extras $w" if keys %$fusion || keys %counts || keys %$ranks;
}
die "size" unless $stats{'all,initialized,baseline'}[0]==240 && $stats{'all,fusion,baseline'}[0]==87
    && $stats{'examples,initialized,baseline'}[0]==4;
print join(',',qw(group base variant),@columns),"\n";
print join(',',$_,@{$stats{$_}}),"\n" for sort keys %stats;
