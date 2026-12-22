use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min sum0);

my @arms=qw(interface shift);
my @waves=qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth twentieth twentyfirst);

sub copies {
    my ($path)=@_;
    return (index_by("$path-reports.csv",'issue'),index_by("$path-receipts.csv",'issue'),
            index_by("$path-edits.csv",qw(issue id)));
}

sub hit {0+($_[0]>0 && $_[0]<=10)}

sub verify {
    my ($r,$p,$s,$after,$bind,$actual,$edits)=@_;
    my $k=$r->{issue};
    die "$k inputs" unless $after && $bind && $s->{manifest} eq $bind->{manifest};
    for (qw(labels registered operation)) {
        die "$k $_" unless $after->{$_}==$r->{$_};
    }
    for (qw(order pool operation_n)) {
        die "$k $_" unless $bind->{$_} eq $p->{$_};
    }
    for (qw(mask interface shift)) {
        die "$k hash" unless $bind->{$_}=~/^[0-9a-f]{64}$/;
    }
    my $n=$bind->{interface_n};
    die "$k count" unless $n=~/^\d+$/ && $n<=$p->{operation_n};
    my @checked;
    for my $e (@$edits) {
        my $a=delete $actual->{"$k/$e->{id}"};
        die "$k identity" unless $a && $a->{registered}==$e->{registered} && $a->{operation}==$e->{operation};
        die "$k mask" unless $a->{interface_flag}<=$e->{operation_flag};
        for my $arm (@arms) {
            my $flag=$a->{$arm.'_flag'};
            die "$k rank" unless $flag=~/^[01]$/ && $a->{$arm}>=1 && $a->{$arm}<=$p->{pool}
                && ($flag ? $a->{$arm}<=$n && $a->{$arm}<=$e->{registered}
                          : $a->{$arm}>$n && $a->{$arm}>=$e->{registered} && $a->{$arm}<=$e->{registered}+$n);
        }
        push @checked,$a;
    }
    for my $arm (@arms) {
        die "$k best" unless $after->{$arm}==(@checked?min(map {$_->{$arm}} @checked):0);
    }
    die "$k marks" unless $after->{marked}==sum0(map {$_->{interface_flag}} @checked);
    return $n;
}

sub summary {
    my $schema=index_by("results/service-contracts.csv",qw(wave issue));
    my $contracts=index_by("results/wsdl50.csv",qw(wave issue));
    my $old=index_by("results/writer-opportunities.csv",qw(wave issue));
    my $new=index_by("results/twentyfirst-target-reports.csv",'issue');
    my @cols=(qw(reports pool labels operations selected promoted marked registered),
              map {($_,$_.'_gain',$_.'_loss')} ('operation',@arms));
    my %stats;
    for my $w (@waves) {
        my $root='whole/results';
        my ($reports,$pins,$labels)=copies("$root/operations46/$w");
        my ($orders,$proof,$actual)=grep(/^$w\//,keys %$contracts) ?
            copies("$root/binding50/$w") : ({},{},{});
        my %edits;
        push @{$edits{$_->{issue}}},$_ for values %$labels;
        for my $k (sort keys %$reports) {
            my $r=$reports->{$k};
            my $p=delete $pins->{$k};
            my $e=delete($edits{$k})||[];
            my $x=$w eq 'twentyfirst' ? delete($new->{$k}) : delete($old->{"$w/$k"});
            my $s=delete $contracts->{"$w/$k"};
            my $files=$schema->{"$w/$k"}{wsdl};
            die "$k inputs" unless $p && $x && $x->{repo} eq $r->{repo} && @$e==$r->{labels}
                && $x->{registered}==hit($r->{registered}) && defined($files);
            my $active=$files>0 && $p->{operation_n}>0;
            die "$k subset" if ($active ? !$s || $s->{files}!=$files : $s);
            my ($n,$after)=(0,{map {$_=>$r->{registered}} @arms});
            if ($active) {
                $after=delete $orders->{$k};
                $n=verify($r,$p,$s,$after,delete($proof->{$k}),$actual,$e);
            }
            my @groups=('all',$w);
            push @groups,'eligible' if $active;
            if ($w eq 'twentyfirst') {
                push @groups,'primary' if $x->{primary};
                push @groups,'newSeparate' if $x->{audited};
            } elsif ($w ne 'twentieth' && $x->{difficult}) {
                push @groups,'difficult';
                push @groups,'separate' if $x->{separate};
            }
            my $base=hit($r->{registered});
            my %t=(reports=>1,pool=>$p->{pool},labels=>$r->{labels},operations=>$p->{operation_n},
                   selected=>0+($n>0),promoted=>$n,marked=>$after->{marked}//0,registered=>$base);
            for my $a ('operation',@arms) {
                my $h=hit($a eq 'operation' ? $r->{$a} : $after->{$a});
                @t{$a,$a.'_gain',$a.'_loss'}=($h,$h*(1-$base),$base*(1-$h));
            }
            for my $g (@groups) {
                $stats{$g}{$_}+=$t{$_} for @cols;
            }
        }
        die "$w extra" if %$pins || %edits || %$orders || %$proof || %$actual;
    }
    die "missing" if %$old || %$new || %$contracts;
    my @checks=qw(reports pool labels operations registered operation operation_gain operation_loss);
    die "population" unless join('/',@{$stats{all}}{@checks}) eq '445/5550772/1687/742/156/150/1/7';
    die "intersection" unless join('/',@{$stats{eligible}}{@checks[0..3,6,7]}) eq '10/532239/26/125/1/1';
    print join(',',group=>@cols),"\n";
    print join(',',$_,@{$stats{$_}}{@cols}),"\n" for sort keys %stats;
}

summary() unless caller;
1;
