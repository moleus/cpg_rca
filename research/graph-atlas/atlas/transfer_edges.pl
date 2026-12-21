use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

sub binding {
    my ($points, $i) = @_;
    my $from=$points->[$i];
    my $use=$from->{edge} eq 'use';
    die 'unknown edge' unless $use || $from->{edge} eq 'store';
    my $as_decl=$from->{op} ne 'write';
    my ($id,$kind)=$as_decl ? @$from{qw(id op)} : @$from{qw(decl kind)};
    die 'invalid binding' unless $id>0 && ($use ? $kind =~ /^(local|parameter)$/ : $kind =~ /^(instance|static)$/);
    if (!$use) {
        my $middle=$points->[$i+1];
        die 'different field' unless !$as_decl && $middle->{id}==$id &&
            $middle->{op} eq $kind && $middle->{edge} eq 'load';
    }
    my $j=$i+($use ? 1 : 2);
    my $to=$points->[$j];
    die 'unbound transfer' unless $to && $to->{op} eq 'read' && $to->{decl}==$id &&
        $to->{kind} eq $kind && $from->{name} eq $to->{name};
    my $arrival=$i ? $points->[$i-1]{edge} : 'start';
    die 'invalid arrival' unless $arrival =~ /^(assign|argument|control|start)$/;
    die 'invalid argument' if $arrival eq 'argument' && $kind ne 'parameter';
    my $origin=$arrival eq 'argument' ? $points->[$i-1] : $from;
    my $owners=(!$origin->{owner} || !$to->{owner}) ? 'unknown' :
        $origin->{owner}==$to->{owner} ? 'same' : 'different';
    return ($kind,$id,$arrival,$owners,$origin->{owner},$to->{owner},$origin->{line},$to->{line});
}

sub main {
    die 'expected summary file' unless @ARGV==1;
    my $base='whole/results/original-witness';
    my @keys=qw(issue method_id mode);
    my $contact=index_by('results/witness-contact.csv',@keys,'rule');
    my %paths;
    for my $r (rows("$base/steps.csv.gz")) {
        next unless $r->{rule} eq 'shortest';
        my $id=join '/',@$r{@keys};
        my $points=$paths{$id} //= [];
        die "order $id" unless @$points==$r->{step};
        push @$points,$r;
    }
    my (%seen,%summary,%pool);
    print join(',',@keys,qw(strict step kind declaration incoming owners from to line read_line compatible patch_contact)),"\n";
    for my $p (rows("$base/paths.csv.gz")) {
        my $id=join '/',@$p{@keys};
        die "duplicate $id" if $seen{$id}++;
        my $path=delete $paths{$id};
        my $length=$path ? scalar @$path : 0;
        die "length $id" unless $length==$p->{distance}+1;
        $pool{$p->{mode}}{$p->{status}}++;
        next if $p->{status} eq 'direct_root' || $p->{status} eq 'unreached';
        die "status $id" unless $p->{role} eq 'none' && $p->{status} eq 'reached';
        my $c=$contact->{"$id/shortest"};
        die "contact $id" unless $c->{status} eq 'reached' && $c->{steps}==$p->{distance};
        my $compatible=0+!($c->{cross} || $c->{ambiguous});
        my $hit=$c->{assessed} ? $c->{any_old} : '';
        my %count;
        for my $i (0..$#$path) {
            my $edge=$path->[$i]{edge};
            next unless $edge eq 'use' || $edge eq 'store';
            my @event=binding($path,$i);
            print join(',',@$p{@keys},$p->{strict},$i,@event,$compatible,$hit),"\n";
            $count{$edge}++;
            my ($kind,undef,$arrival,$owners)=@event;
            for my $group ('all',($p->{strict} ? 'strict' : ())) {
                my $name=join(',',$group,$p->{mode},$kind);
                my $a=($summary{$name} //= {});
                $a->{events}++;
                $a->{$arrival}++;
                $a->{$owners}++;
                $a->{methods}{$id}=1;
                $a->{reports}{$p->{issue}}=1;
                $a->{paired}{$p->{issue}}=1 if $compatible;
                $a->{contact}{$p->{issue}}=1 if $compatible && $hit;
                $a->{change}{$p->{issue}}=1 if $owners eq 'different';
            }
        }
        for my $edge (qw(use store)) {
            die "count $id" unless ($count{$edge}//0)==$p->{$edge};
        }
        die "missing load $id" unless $p->{store}==$p->{load};
    }
    die 'unaccounted paths' if keys %paths || keys(%seen)!=1944;
    for my $mode (qw(values receiver)) {
        my $n=$pool{$mode};
        die "denominator $mode" unless $n->{direct_root}==122 &&
            $n->{reached}==($mode eq 'values' ? 366 : 389) && $n->{reached}+$n->{unreached}==850;
        for my $group (qw(all strict)) {
            $summary{join ',',$group,$mode,$_} //= {} for qw(local parameter instance static);
        }
    }
    my @metrics=qw(events argument assign start control same different unknown);
    open my $out,'>:raw',$ARGV[0] or die "$ARGV[0] $!";
    print $out join(',',qw(group mode kind),@metrics,qw(methods reports new_owner_reports compatible_reports contact_reports)),"\n";
    for my $k (sort keys %summary) {
        my $s=$summary{$k};
        print $out join(',',$k,(map { $s->{$_}//0 } @metrics),
            (map {scalar keys %{$s->{$_}}} qw(methods reports change paired contact))),"\n";
    }
    close $out or die "$ARGV[0] $!";
}

main() unless caller;
1;
